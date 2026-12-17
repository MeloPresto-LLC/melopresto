// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

//! Compare the existing Rustls paired record path with identically framed TCP.
//! Only ephemeral localhost listeners are used. The TCP baseline is not a product mode.
//! Excludes pairing setup, Wi-Fi, app polling, engraving, and audio. Emits raw RTT CSV.

use melo_realtime_session::score_tls::{PairedSocket, PairingWindow};
use std::{
    io::{self, Read, Write},
    net::{TcpListener, TcpStream},
    thread,
    time::{Duration, Instant},
};
const N: usize = 5200;
fn deadline() -> Instant {
    Instant::now() + Duration::from_secs(4)
}
fn listener() -> io::Result<TcpListener> {
    TcpListener::bind("127.0.0.1:0")
}
fn plain_read(s: &mut TcpStream) -> io::Result<Vec<u8>> {
    let mut len = [0; 2];
    s.read_exact(&mut len)?;
    let mut payload = vec![0; u16::from_be_bytes(len) as usize];
    s.read_exact(&mut payload)?;
    Ok(payload)
}
fn plain_write(s: &mut TcpStream, data: &[u8]) -> io::Result<()> {
    let mut record = Vec::with_capacity(2 + data.len());
    record.extend_from_slice(&(data.len() as u16).to_be_bytes());
    record.extend_from_slice(data);
    s.write_all(&record)
}
fn settings(s: &TcpStream) -> io::Result<()> {
    s.set_nodelay(true)?;
    s.set_read_timeout(Some(Duration::from_secs(4)))?;
    s.set_write_timeout(Some(Duration::from_secs(4)))
}
fn plain() -> io::Result<(TcpStream, thread::JoinHandle<io::Result<()>>)> {
    let l = listener()?;
    let addr = l.local_addr()?;
    let h = thread::spawn(move || {
        let (mut s, _) = l.accept()?;
        settings(&s)?;
        for _ in 0..N {
            let bytes = plain_read(&mut s)?;
            plain_write(&mut s, &bytes)?;
        }
        Ok(())
    });
    let s = TcpStream::connect(addr)?;
    settings(&s)?;
    Ok((s, h))
}
fn encrypted() -> io::Result<(PairedSocket, thread::JoinHandle<io::Result<()>>)> {
    let l = listener()?;
    let addr = l.local_addr()?;
    let (mut window, invite) = PairingWindow::open(deadline(), 1)?;
    let h = thread::spawn(move || {
        let (s, _) = l.accept()?;
        settings(&s)?;
        let mut s = window.accept(s, deadline())?;
        for _ in 0..N {
            let bytes = s.read_frame(deadline())?;
            s.write_frame(deadline(), &bytes)?;
        }
        Ok(())
    });
    let s = TcpStream::connect(addr)?;
    settings(&s)?;
    Ok((invite.connect(s, deadline())?, h))
}
fn main() -> io::Result<()> {
    let (mut p, ph) = plain()?;
    let (mut t, th) = encrypted()?;
    println!("bytes,plain_us,tls_us");
    for n in 0..N {
        let mut payload = [0u8; 64];
        let bytes = if (n / 2) % 2 == 0 { 8 } else { 64 };
        payload[..8].copy_from_slice(&(n as u64).to_be_bytes());
        let msg = &payload[..bytes];
        let mut run_plain = || -> io::Result<f64> {
            let tick = Instant::now();
            plain_write(&mut p, msg)?;
            assert_eq!(plain_read(&mut p)?, msg);
            Ok(tick.elapsed().as_secs_f64() * 1e6)
        };
        let mut run_tls = || -> io::Result<f64> {
            let tick = Instant::now();
            t.write_frame(deadline(), msg)?;
            assert_eq!(t.read_frame(deadline())?, msg);
            Ok(tick.elapsed().as_secs_f64() * 1e6)
        };
        let (p, t) = if n % 2 == 0 {
            (run_plain()?, run_tls()?)
        } else {
            let t = run_tls()?;
            (run_plain()?, t)
        };
        if n >= 200 {
            println!("{bytes},{p:.3},{t:.3}");
        }
    }
    ph.join().unwrap()?;
    th.join().unwrap()?;
    Ok(())
}
