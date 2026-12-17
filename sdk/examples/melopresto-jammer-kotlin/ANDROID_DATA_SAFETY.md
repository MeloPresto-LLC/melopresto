# Android Play Data-safety facts for MeloPresto™ Jammer

Debug and Play Release start disconnected. In Jammer, tapping **Pair Jammer
with MeloPresto™ Score** starts local discovery with Android’s `NsdManager`.
Jammer uses the `INTERNET` permission to send the notes you play over a
pinned TLS connection to MeloPresto™ Score on your computer after pairing.
The link does not upload content to a service or use
advertising identifiers, analytics, contacts, location or background tracking.
