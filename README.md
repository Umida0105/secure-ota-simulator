# Secure OTA Simulator

[![CI](https://github.com/Umida0105/secure-ota-simulator/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Umida0105/secure-ota-simulator/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-ready-2496ED?logo=docker&logoColor=white)](docker-compose.yml)

**How does a car install a software update without trusting the network, the
server, or even the update itself?** This project simulates a secure automotive
over-the-air (OTA) update, from signed release to automatic rollback, in Docker
Compose.

| Security control             | What it does                                                         |
| ---------------------------- | -------------------------------------------------------------------- |
| **Mutual TLS 1.3**           | Only vehicles with a valid certificate can reach the update service  |
| **Ed25519 signatures**       | A compromised server cannot push malicious firmware                  |
| **A/B slots and rollback**   | A faulty update returns the vehicle to its last working version      |
| **Hardware and size checks** | Wrong-model and oversized images are refused before download         |
| **Downgrade protection**     | Older signed releases cannot be replayed                             |
| **Network isolation**        | Vehicles can reach only the gateway, never the OTA server            |

**Tech stack:** Python, Nginx, OpenSSL, Docker Compose, Bash, GitHub Actions,
Gitleaks, Trivy

## How It Works

```mermaid
flowchart TB
    SIGN["Offline signing<br/>Ed25519 private key"] -->|"signed manifest + firmware"| SERVER

    subgraph internal["ota_internal (isolated network)"]
        SERVER["OTA server"]
    end

    GATEWAY["Nginx gateway<br/>mTLS and rate limiting"]
    SERVER <-->|"HTTP"| GATEWAY

    subgraph fleet["ota_fleet"]
        ECU["ECU client"]
        VERIFY{"Signature, hardware,<br/>size, version, and<br/>SHA-256 valid?"}
        TRIAL["Trial boot from slot B"]
        HEALTH{"Healthy?"}
        REJECT["Reject update<br/>stay on slot A"]
        COMMIT["Commit slot B"]
        ROLLBACK["Roll back to slot A"]
    end

    GATEWAY <-->|"mTLS 1.3"| ECU
    ECU --> VERIFY
    VERIFY -->|"no"| REJECT
    VERIFY -->|"yes"| TRIAL
    TRIAL --> HEALTH
    HEALTH -->|"yes"| COMMIT
    HEALTH -->|"no"| ROLLBACK
```

The signing key never reaches the server, and each vehicle verifies updates with
a public key it already holds. Switching slots is a single atomic file
replacement, so an interruption cannot leave the vehicle between two versions.

Read more in the [architecture](docs/architecture.md) and
[STRIDE threat model](docs/threat-model.md).

## Quick Start

Requirements: Docker with Compose, Bash, and OpenSSL 3. On Windows, use Git Bash.

```bash
git clone https://github.com/Umida0105/secure-ota-simulator.git
cd secure-ota-simulator
```

Generate the keys, build and sign the demo firmware, and start everything with
one command:

```bash
scripts/generate-certs.sh && scripts/prepare-packages.sh && HOST_UID=$(id -u) docker compose up --build
```

For later runs, use only the last part: `HOST_UID=$(id -u) docker compose up`.
To stop the simulator and reset both vehicles, run `docker compose down -v`.

## What You Will See

Two virtual vehicles start on version 1.0.0 and receive the same 1.1.0 update.

**`ecu-01`: successful update**

```text
INFO Manifest signature verified: version 1.1.0
INFO Switched to slot_b for a trial boot
INFO TRIAL BOOT: slot_b, version 1.1.0 (attempt 1 of 3)
INFO UPDATE COMMITTED: slot_b, version 1.1.0
```

**`ecu-02-faulty`: failed update and automatic rollback**

```text
INFO TRIAL BOOT: slot_b, version 1.1.0 (attempt 1 of 3)
ERROR HEALTH CHECK FAILED: simulated crash (SIMULATE_CRASH_AFTER_BOOT=true)
WARNING ROLLBACK STARTED: slot_b -> slot_a
WARNING ROLLBACK COMPLETE: slot_a is active, version 1.0.0
WARNING Skipping version 1.1.0: it was rolled back
```

## Testing

```bash
tests/test_rollback.sh
```

The end-to-end test runs 18 checks in an isolated Compose project:

| Scenario                                        | Expected result                        |
| ----------------------------------------------- | -------------------------------------- |
| Valid update                                    | Committed and running from slot B      |
| Crash after update                              | Rolled back, even after a restart      |
| Request without a client certificate            | Rejected with HTTP 400                 |
| Direct connection from a vehicle to the server  | Unreachable                            |
| Tampered manifest or firmware                   | Rejected                               |
| Wrong hardware, oversized image, or downgrade   | Rejected                               |

The [CI workflow](.github/workflows/ci.yml) runs on every push and pull request.
It scans for leaked secrets with Gitleaks, reports HIGH and CRITICAL image
vulnerabilities with Trivy, and validates the scripts and Compose configuration.
The end-to-end test is currently run locally.

## Project Structure

```text
ecu-client/   Vehicle client: verification, A/B slots, and rollback
gateway/      Nginx mTLS gateway configuration
ota-server/   Update server
scripts/      Certificate generation, packaging, and signing
tests/        End-to-end integration test
docs/         Architecture and threat model
```

## Scope

This is an educational simulator, not production vehicle software. Containers
stand in for ECUs, reboots are simulated by restarting the client process, and
there is no hardware root of trust. See the
[residual risks](docs/threat-model.md#residual-risks) for known gaps.

## Contributing and Security

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Report
vulnerabilities privately as described in [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) © 2026 Umida Salyyeva
