# iX2500 Wi-Fi and touchscreen feasibility

Keep USB acquisition as the supported path. This assessment covers source
and manufacturer documentation only. No device or network tests were run.

## Wireless acquisition (#924)

PFU describes [access point operation and selecting a scanner by IP in
ScanSnap Home](https://scansnap-faq.pfu.ricoh.com/hc/en-us/articles/37065558287641-ScanSnap-iX2500-iX1600-iX1500-that-is-already-connected-to-Wi-Fi-cannot-connect-to-my-computer)
and [one-to-one Direct Connect mode](https://www.pfu.ricoh.com/global/scanners/topics/news20251015-1/).
The reviewed materials provide no open scanning protocol or discovery API
for this application. Wi-Fi association alone does not establish that a
SANE client can acquire images. The project's build registers a USB
device in the Fujitsu backend. Changing `IX2500_DEVICE` to an IP address
would leave the missing transport unresolved.

Defer wireless control until there is a documented compatible backend or
interface. If one becomes available, test a separate client configuration
on an isolated LAN with one known scanner, without changing the USB build.
Use the supported device picker or explicitly configured address. Require
one unambiguous device, a numbered two-sheet duplex run in order, four
distinct images, clean idle recovery and a successful USB regression run.
Stop on ambiguous selection, a connection failure or a stalled panel.

## Touchscreen initiation (#926)

There are two distinct possibilities.

* **Local USB trigger.** In the pinned SANE 1.4.0 source,
  `backend/fujitsu.c` exposes `OPT_SCAN_SW` and `OPT_FUNCTION` conditionally
  through `get_hardware_status`. Whether this iX2500 maps a touch to an
  observable switch is unknown. The current CLI has no event listener.
* **Scanner-managed delivery.** PFU documents a [touchscreen network-folder
  profile and time-server requirement](https://www.pfu.ricoh.com/global/scanners/topics/news20251015-1/).
  [Profile setup](https://www.pfu.ricoh.com/global/scanners/scansnap/software/sshome/)
  uses vendor software. A compatible scanner can then send a file to
  [a local SMB share over IPv4](https://www.pfu.ricoh.com/imaging/downloads/manual/scansnap_help/en/pc/topic/ope_basic_networkfolder.html?model=ix2500),
  including [searchable PDF on updated firmware](https://www.pfu.ricoh.com/global/scanners/topics/news20260303/).
  This delivers a finished file. The current replay command expects numbered
  PNG pairs and cannot consume that PDF. Defer this route for a vendor-free
  installation.

### Proposed isolated panel test

1. With the operator present, no loaded media and no active job, check
   whether SANE exposes an active, readable scan switch. Stop if unavailable.
2. Observe idle, one deliberate press and release, then idle again. Reject
   a stuck signal, repeated events, interference from another profile or a
   device error. Never store a device listing or user profile in source.
3. Only after a reliable signal, test an opt-in listener with synthetic
   sheets. Release its device handle before handing one rising edge to the
   existing CLI. Ignore further presses while busy and require release and
   idle before rearming. Verify one complete batch per press and manual
   USB operation after stopping the listener.
4. If separately evaluating a preconfigured network profile, isolate the
   share, keep SMB1 disabled and use disposable sheets. Check time sync,
   permissions, file completeness and behaviour when the destination is
   unavailable. Keep credentials and scan files outside the checkout.
