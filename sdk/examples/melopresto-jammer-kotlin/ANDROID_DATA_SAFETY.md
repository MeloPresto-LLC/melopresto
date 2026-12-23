# Android Play Data-safety facts for MeloPresto™ Jammer

Debug and Play Release start disconnected. In Jammer, tapping **Pair Jammer
with MeloPresto™ Score** starts local discovery with Android’s `NsdManager`.
Jammer uses the `INTERNET` permission to send the notes you play over a
pinned TLS connection to MeloPresto™ Score on your computer after pairing.
The link does not upload content to a service or use
advertising identifiers, analytics, contacts, location or background tracking.

On first run, before Jammer's own screens and connections, the app asks the Google Play Age Signals API for an age range. Jammer uses the answer once to decide whether to continue. It does not store, log or send the range. When there is no answer, Jammer asks for a month and year of birth, checks them on the device and discards them. In the United States (based on the device's region setting, with no GPS or location permission), Jammer also asks for the person's state of residence, checks it on the device and discards it; choosing Connecticut stops signup without creating an account or storing anything. Otherwise the app keeps one word on the device: passed or locked out.

Jammer has no cloud data collection. Any future collection must first be allowed by `mayCollectCloudData` in [the age-gate module](age-gate/README.md).
