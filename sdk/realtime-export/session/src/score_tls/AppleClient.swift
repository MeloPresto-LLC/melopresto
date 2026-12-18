// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
import CryptoKit
import Foundation
import Network
import Security

// The Rust network worker owns one retained handle. Network callbacks use
// weak references and never keep a pointer into a Rust buffer after return.
private final class AppleClient {
    let queue = DispatchQueue(label: "org.melopresto.score.tls")
    let connection: NWConnection
    var ready = false
    var failed = false
    var sending = false
    var incoming = Data()
    var eof = false

    init(host: String, port: NWEndpoint.Port, pin: Data) {
        let tls = NWProtocolTLS.Options()
        let options = tls.securityProtocolOptions
        let name = "score-pairing.invalid"
        let protocolName = "melopresto-score/2"
        sec_protocol_options_set_min_tls_protocol_version(options, .TLSv13)
        sec_protocol_options_set_max_tls_protocol_version(options, .TLSv13)
        sec_protocol_options_set_tls_server_name(options, name)
        sec_protocol_options_add_tls_application_protocol(options, protocolName)
        sec_protocol_options_set_tls_resumption_enabled(options, false)
        sec_protocol_options_set_tls_tickets_enabled(options, false)
        sec_protocol_options_set_verify_block(options, { _, trust, complete in
            let peer = sec_trust_copy_ref(trust).takeRetainedValue()
            guard let chain = SecTrustCopyCertificateChain(peer) as? [SecCertificate],
                  let leaf = chain.first, SecCertificateCopyData(leaf) as Data == pin,
                  SecTrustSetPolicies(peer, SecPolicyCreateSSL(true, name as CFString)) == errSecSuccess,
                  SecTrustSetAnchorCertificates(peer, [leaf] as CFArray) == errSecSuccess,
                  SecTrustSetAnchorCertificatesOnly(peer, true) == errSecSuccess,
                  SecTrustSetNetworkFetchAllowed(peer, false) == errSecSuccess else {
                complete(false)
                return
            }
            complete(SecTrustEvaluateWithError(peer, nil))
        }, queue)
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        connection = NWConnection(host: NWEndpoint.Host(host), port: port,
                                  using: NWParameters(tls: tls, tcp: tcp))
        connection.stateUpdateHandler = { [weak self] state in
            guard let self else { return }
            switch state {
            case .ready:
                guard let tls = self.connection.metadata(definition: NWProtocolTLS.definition) as? NWProtocolTLS.Metadata,
                      Self.negotiatedProtocol(tls.securityProtocolMetadata) == protocolName else {
                    self.failed = true
                    self.connection.cancel()
                    return
                }
                self.ready = true
                self.receive()
            case .waiting, .failed, .cancelled:
                self.failed = true
            default: break
            }
        }
        connection.start(queue: queue)
    }

    private static func negotiatedProtocol(_ metadata: sec_protocol_metadata_t) -> String? {
        if #available(iOS 18.5, macOS 15.5, *) {
            guard let value = sec_protocol_metadata_copy_negotiated_protocol(metadata) else { return nil }
            defer { free(UnsafeMutableRawPointer(mutating: value)) }
            return String(cString: value)
        } else {
            return sec_protocol_metadata_get_negotiated_protocol(metadata).map(String.init(cString:))
        }
    }

    // Keep at most one read and one send in flight. The worker must drain
    // this chunk before another receive is scheduled.
    func receive() {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 16384) { [weak self] bytes, _, done, error in
            guard let self else { return }
            self.eof = done || error != nil
            self.incoming = bytes ?? Data()
            if self.incoming.isEmpty && !self.eof { self.receive() }
        }
    }

    static func borrow(_ handle: UnsafeMutableRawPointer) -> AppleClient {
        Unmanaged<AppleClient>.fromOpaque(handle).takeUnretainedValue()
    }
}

@_cdecl("melo_tls_code")
func fingerprint(_ data: UnsafePointer<UInt8>, _ count: Int) -> UInt32 {
    SHA256.hash(data: Data(bytes: data, count: count)).prefix(4).reduce(UInt32(0)) { ($0 << 8) | UInt32($1) }
}

@_cdecl("melo_tls_open")
func openClient(_ host: UnsafePointer<CChar>, _ port: UInt16, _ pin: UnsafePointer<UInt8>,
                _ count: Int) -> UnsafeMutableRawPointer? {
    guard let port = NWEndpoint.Port(rawValue: port) else { return nil }
    let client = AppleClient(host: String(cString: host), port: port, pin: Data(bytes: pin, count: count))
    return Unmanaged.passRetained(client).toOpaque()
}

// A negative result is terminal, zero means pending, positive means ready.
@_cdecl("melo_tls_writable")
func writable(_ handle: UnsafeMutableRawPointer) -> Int {
    let client = AppleClient.borrow(handle)
    return client.queue.sync {
        if client.failed { return -1 }
        return client.ready && !client.sending ? 1 : 0
    }
}

@_cdecl("melo_tls_send")
func sendBytes(_ handle: UnsafeMutableRawPointer, _ bytes: UnsafePointer<UInt8>, _ count: Int) -> Bool {
    let client = AppleClient.borrow(handle)
    return client.queue.sync {
        guard client.ready && !client.failed && !client.sending else { return false }
        client.sending = true
        client.connection.send(content: Data(bytes: bytes, count: count), completion: .contentProcessed { [weak client] error in
            client?.sending = false
            if error != nil { client?.failed = true }
        })
        return true
    }
}

@_cdecl("melo_tls_read")
func readBytes(_ handle: UnsafeMutableRawPointer, _ bytes: UnsafeMutablePointer<UInt8>, _ count: Int) -> Int {
    let client = AppleClient.borrow(handle)
    return client.queue.sync {
        if client.incoming.isEmpty { return client.failed || client.eof ? -1 : 0 }
        let length = min(count, client.incoming.count)
        client.incoming.copyBytes(to: bytes, count: length)
        client.incoming.removeFirst(length)
        if client.incoming.isEmpty && !client.eof { client.receive() }
        return length
    }
}

@_cdecl("melo_tls_close")
func closeClient(_ handle: UnsafeMutableRawPointer) {
    Unmanaged<AppleClient>.fromOpaque(handle).takeRetainedValue().connection.cancel()
}
