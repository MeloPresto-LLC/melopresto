// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! Nonblocking client interface to AppleClient.swift. Only the Jammer
//! network worker calls these functions, including during cancellation.
use super::{denied, PairedSocket, PairedTransport, PairingInvitation};
use std::ffi::{c_char, c_void, CString};
use std::io;
use std::net::SocketAddr;
use std::ptr::NonNull;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

extern "C" {
    fn melo_tls_code(data: *const u8, count: usize) -> u32;
    fn melo_tls_open(host: *const c_char, port: u16, pin: *const u8, count: usize) -> *mut c_void;
    fn melo_tls_writable(handle: *mut c_void) -> isize;
    fn melo_tls_send(handle: *mut c_void, bytes: *const u8, count: usize) -> bool;
    fn melo_tls_read(handle: *mut c_void, bytes: *mut u8, count: usize) -> isize;
    fn melo_tls_close(handle: *mut c_void);
}

pub(super) struct Client(NonNull<c_void>);

impl Drop for Client {
    fn drop(&mut self) {
        // SAFETY: open transfers one retained Swift reference to this unique owner.
        unsafe { melo_tls_close(self.0.as_ptr()) }
    }
}

impl Client {
    pub(super) fn writable(&self) -> io::Result<bool> {
        // SAFETY: the handle remains live until Drop.
        match unsafe { melo_tls_writable(self.0.as_ptr()) } {
            1 => Ok(true),
            0 => Ok(false),
            _ => Err(denied()),
        }
    }

    pub(super) fn send(&mut self, bytes: &[u8]) -> io::Result<()> {
        // SAFETY: Swift copies the slice before returning to this worker.
        if unsafe { melo_tls_send(self.0.as_ptr(), bytes.as_ptr(), bytes.len()) } {
            Ok(())
        } else {
            Err(denied())
        }
    }

    pub(super) fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        // SAFETY: the write is synchronous and limited to the supplied capacity.
        match unsafe { melo_tls_read(self.0.as_ptr(), bytes.as_mut_ptr(), bytes.len()) } {
            n if n < 0 => Err(io::ErrorKind::UnexpectedEof.into()),
            0 => Err(io::ErrorKind::WouldBlock.into()),
            n => Ok(n as usize),
        }
    }
}

impl PairingInvitation {
    pub fn display_code(&self) -> String {
        // SAFETY: CryptoKit reads this immutable slice synchronously.
        let hash = unsafe { melo_tls_code(self.certificate.as_ptr(), self.certificate.len()) };
        format!("{:06}", hash % 1_000_000)
    }

    pub fn connect_apple(
        self,
        peer: SocketAddr,
        cancel: &AtomicBool,
        deadline: Instant,
    ) -> io::Result<Option<PairedSocket>> {
        if cancel.load(Ordering::Acquire) {
            return Ok(None);
        }
        let host = CString::new(peer.ip().to_string()).map_err(|_| denied())?;
        // SAFETY: both the numeric host and DER pin are copied during open.
        let raw = unsafe {
            melo_tls_open(
                host.as_ptr(),
                peer.port(),
                self.certificate.as_ptr(),
                self.certificate.len(),
            )
        };
        let mut connection = Client(NonNull::new(raw).ok_or_else(denied)?);
        let mut offered = false;
        while !cancel.load(Ordering::Acquire) {
            if Instant::now() >= deadline {
                return Err(io::ErrorKind::TimedOut.into());
            }
            if !offered {
                // Swift publishes readiness only after pin, TLS and ALPN checks.
                if connection.writable()? {
                    connection.send(self.secret.as_ref())?;
                    offered = true;
                }
            } else {
                let mut ack = [0];
                match connection.read(&mut ack) {
                    Ok(1) if ack == [1] => {
                        return Ok(Some(PairedSocket {
                            connection: PairedTransport::Apple(connection),
                            failed: false,
                        }))
                    }
                    Err(e) if e.kind() == io::ErrorKind::WouldBlock => {}
                    _ => return Err(denied()),
                }
            }
            std::thread::sleep(Duration::from_millis(2));
        }
        Ok(None)
    }
}
