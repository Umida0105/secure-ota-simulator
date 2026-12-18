# Architecture

> **Status:** Initial draft. This document describes the intended design. The
> certificate and signing scripts and the mTLS gateway are implemented; other
> components are not, and details may change.

## Overview

secure-ota-simulator models an automotive over-the-air (OTA) update pipeline
using Docker Compose. It demonstrates three complementary controls:

1. **Mutual TLS (mTLS)** authenticates the vehicle and the server to each other
   and protects data in transit.
2. **Ed25519 signatures** prove the authenticity and integrity of an update,
   independently of the server and channel that delivered it.
3. **A/B partitions with rollback** keep a known-good image available when an
   update fails.

## Components

| Component      | Responsibility                                                     |
| -------------- | ------------------------------------------------------------------ |
| OTA server     | Authenticates vehicles and serves manifests and firmware images    |
| Vehicle client | Downloads, verifies, installs, and activates updates               |
| Signing tool   | Signs release manifests offline with the Ed25519 private key       |
| Simulator CA   | Issues the server and vehicle certificates used for mTLS           |

```mermaid
flowchart LR
    CA[Simulator CA] -. server certificate .-> S[OTA server]
    CA -. client certificate .-> V[Vehicle client]
    T[Offline signing tool] -- signed manifest and image --> S
    V <-- mTLS --> S
    V --> A[(Slot A)]
    V --> B[(Slot B)]
```

The signing key and the CA key are separate. Neither is available to the OTA
server, so compromising the server does not allow an attacker to sign firmware.

## Mutual TLS

- The client validates the server's certificate chain and hostname.
- The server requires a client certificate issued by the simulator CA and
  derives the vehicle's identity from it.
- TLS 1.3 is the intended minimum version.
- Connections fail closed: there is no fallback to unauthenticated transport.

## Update Signing

Each release has a manifest containing at least the target hardware, firmware
version, image size, and SHA-256 image digest. The signing tool signs the exact
manifest bytes with Ed25519. The vehicle holds only the public key, which is
provisioned in advance and never fetched from the OTA server.

Before activating an update, the vehicle:

1. Verifies the manifest signature before trusting any manifest field.
2. Checks hardware compatibility.
3. Rejects versions that are not newer than the committed version.
4. Verifies the image size and digest against the manifest.

A failure at any step aborts the update and leaves the active slot unchanged.

## A/B Partitions and Rollback

The vehicle has two firmware slots. Updates are always written to the inactive
slot, so the running image is never modified.

```mermaid
stateDiagram-v2
    [*] --> Committed
    Committed --> Staged: Image written and verified
    Committed --> Committed: Verification failed
    Staged --> Trial: Switch slot and reboot
    Trial --> Committed: Health checks passed
    Trial --> RolledBack: Health checks failed or boot attempts exhausted
    RolledBack --> Committed: Previous slot restored
```

A new image first boots in a trial state with a limited number of attempts. It
is committed only after its health checks pass. Otherwise, the vehicle returns
to the previous slot.

Automatic rollback and downgrade protection are distinct. The committed version
advances only after a successful trial, so returning to the previous slot
remains possible while offers of older releases are still rejected.

## Update Sequence

```mermaid
sequenceDiagram
    participant V as Vehicle client
    participant S as OTA server
    V->>S: Establish mTLS connection
    V->>S: Request update manifest
    S-->>V: Manifest and signature
    V->>V: Verify signature, hardware, and version
    V->>S: Download image
    S-->>V: Firmware image
    V->>V: Write to inactive slot and verify digest
    V->>V: Switch slot and run health checks
    alt Healthy
        V->>V: Commit new slot
    else Unhealthy
        V->>V: Roll back to previous slot
    end
    V->>S: Report result
```

## Simulation Limits

Containers and files stand in for vehicle hardware and flash partitions. The
simulator does not provide a hardware root of trust, secure boot, a hardware
security module, or real ECU and in-vehicle network behavior.

## Related Documents

- [Threat model](threat-model.md)
