# Architecture

> **Status:** Draft. The design described here is implemented by the simulator
> except where noted, and details may change.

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
| Gateway        | Terminates mTLS, rate-limits clients, and forwards to the server   |
| OTA server     | Serves the signed manifest and firmware images                     |
| Vehicle client | Downloads, verifies, installs, and activates updates               |
| Signing tool   | Signs release manifests offline with the Ed25519 private key       |
| Simulator CA   | Issues the server and vehicle certificates used for mTLS           |

```mermaid
flowchart LR
    CA[Simulator CA] -. server certificate .-> G[Gateway]
    CA -. client certificate .-> V[Vehicle client]
    T[Offline signing tool] -- signed manifest and image --> S[OTA server]
    V <-- mTLS --> G
    G <-- internal HTTP --> S
    V --> A[(Slot A)]
    V --> B[(Slot B)]
```

Two networks separate these components. Vehicles join only `ota_fleet`, and the
OTA server joins only `ota_internal`, which has no external connectivity. The
gateway is the only service on both, so vehicles cannot bypass mTLS.

The signing key and the CA key are separate. Neither is available to the OTA
server, so compromising the server does not allow an attacker to sign firmware.

## Mutual TLS

- The client validates the server's certificate chain and hostname.
- The gateway requires a client certificate issued by the simulator CA and
  passes the vehicle's identity to the OTA server in the `X-Client-CN` header.
- TLS 1.3 is the minimum version.
- Connections fail closed: there is no fallback to unauthenticated transport.

## Update Signing

Each release has a manifest containing the firmware version, hardware ID, image
size, SHA-256 image digest, and creation time. The signing tool signs the exact
manifest bytes with Ed25519. The vehicle holds only the public key, which is
provisioned in advance and never fetched from the OTA server.

Before activating an update, the vehicle:

1. Verifies the manifest signature before trusting any manifest field.
2. Checks that the hardware ID matches its own.
3. Rejects images larger than its slot capacity.
4. Rejects versions older than the committed version and skips the current one.
5. Enforces the signed size while downloading, then verifies the digest.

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

The active slot, trial status, and installed versions are kept in one state file
that is replaced atomically. Activation and rollback are therefore each a single
atomic operation. A reboot is simulated by restarting the client process.

A new image first boots in a trial state with a limited number of attempts. It
is committed only after its health checks pass. Otherwise, the vehicle returns
to the previous slot and does not install the failed version again.

Automatic rollback and downgrade protection are distinct. The committed version
advances only after a successful trial, so returning to the previous slot
remains possible while offers of older releases are still rejected.

## Update Sequence

```mermaid
sequenceDiagram
    participant V as Vehicle client
    participant S as Gateway and OTA server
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
```

Reporting update results to the server is not implemented yet.

## Running the Simulator

```bash
scripts/generate-certs.sh
scripts/prepare-packages.sh
docker compose up --build
```

`ecu-01` installs and commits version 1.1.0. `ecu-02-faulty` installs the same
release, fails its health check, and rolls back to version 1.0.0.

On Linux, private keys are readable only by the user who generated them, so the
containers must run with that user's ID. The default is 1000. If yours differs,
run `export HOST_UID=$(id -u)` before starting the simulator.

Run the end-to-end tests with `tests/test_rollback.sh`. They use a separate
Compose project and do not affect a running simulator.

## Simulation Limits

Containers and files stand in for vehicle hardware and flash partitions. The
simulator does not provide a hardware root of trust, secure boot, a hardware
security module, or real ECU and in-vehicle network behavior.

## Related Documents

- [Threat model](threat-model.md)
