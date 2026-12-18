// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
import Foundation

@main
struct AppleProbe: Decodable {
    let port: UInt16
    let pin: [UInt8]
    let code: String
    let secret: [UInt8]
    let mismatch: Bool

    static func main() throws {
        let input = FileHandle.standardInput.readDataToEndOfFile()
        let probe = try JSONDecoder().decode(Self.self, from: input)
        probe.run()
    }

    func run() {
        precondition(String(format: "%06u", fingerprint(pin, pin.count) % 1_000_000) == code)
        let client = openClient("127.0.0.1", port, pin, pin.count)!
        defer { closeClient(client) }
        let deadline = ProcessInfo.processInfo.systemUptime + 6
        func wait(_ operation: () -> Int) -> Int {
            while ProcessInfo.processInfo.systemUptime < deadline {
                let result = operation()
                if result != 0 { return result }
                Thread.sleep(forTimeInterval: 0.002)
            }
            fatalError("Apple client timed out")
        }
        let ready = wait { writable(client) }
        if mismatch {
            precondition(ready < 0)
            return
        }
        precondition(ready > 0 && sendBytes(client, secret, secret.count))
        func readByte() -> UInt8 {
            var byte: UInt8 = 0
            precondition(wait { readBytes(client, &byte, 1) } == 1)
            return byte
        }
        precondition(readByte() == 1)
        precondition(wait { writable(client) } > 0)
        let frame: [UInt8] = [0, 4] + Array("ping".utf8)
        precondition(sendBytes(client, frame, frame.count))
        let reply = (0..<6).map { _ in readByte() }
        precondition(reply == [0, 4] + Array("pong".utf8))
    }
}
