# Threat Model

> **Status:** Initial draft. The mitigations below are design goals. Only the
> gateway mTLS controls and the signing scripts have been implemented so far.

This document uses STRIDE to identify threats to the system described in
[architecture.md](architecture.md).

## Assets

| Asset                           | Property to protect              |
| ------------------------------- | -------------------------------- |
| Ed25519 signing private key     | Confidentiality, controlled use  |
| CA private key                  | Confidentiality, controlled use  |
| Vehicle and server private keys | Confidentiality                  |
| Trusted public key on vehicle   | Integrity                        |
| Firmware images and manifests   | Integrity, authenticity          |
| Slot and version state          | Integrity, availability          |

## Trust Boundaries

1. **Vehicle to OTA server:** the network is considered hostile.
2. **Release signing to OTA server:** the server distributes signed artifacts
   but is not trusted to create them.
3. **Vehicle client to slot storage:** stored data is verified before
   activation.

## Attacker Capabilities

The attacker may observe, modify, replay, or drop network traffic, connect to
the server with arbitrary certificates, or compromise the OTA server.

The attacker is assumed not to have the signing private key, the CA private key,
or control of the host running the simulator.

## Threats and Mitigations

| ID   | STRIDE                 | Threat                                        | Planned mitigation                                                    |
| ---- | ---------------------- | --------------------------------------------- | --------------------------------------------------------------------- |
| T-01 | Spoofing               | A rogue server impersonates the OTA server    | Server certificate and hostname validation                            |
| T-02 | Spoofing               | An unauthorized client poses as a vehicle     | Mandatory client certificates                                         |
| T-03 | Tampering              | Firmware is modified in transit               | TLS, signed manifest, image digest                                    |
| T-04 | Tampering              | A compromised server distributes malware      | Offline Ed25519 signing and pre-provisioned public key                |
| T-05 | Tampering              | An old, vulnerable signed release is replayed | Reject versions not newer than the committed version                  |
| T-06 | Tampering              | Firmware for different hardware is installed  | Signed hardware identifier checked by the vehicle                     |
| T-07 | Repudiation            | An update result cannot be attributed         | Server logs tied to the client certificate identity                   |
| T-08 | Information disclosure | Update traffic is intercepted                 | TLS encryption                                                        |
| T-09 | Information disclosure | Keys are committed to the repository          | `.gitignore` rules, local key generation, and review                  |
| T-10 | Denial of service      | A faulty or interrupted update bricks a unit  | Inactive-slot writes, trial boot, and automatic rollback              |
| T-11 | Denial of service      | An oversized image exhausts storage           | Enforce the signed image size while downloading                       |
| T-12 | Elevation of privilege | Unsigned code becomes the active firmware     | Verify before activation and fail closed                              |

## Residual Risks

- **Signing key compromise:** an attacker with this key can sign malicious
  firmware. Key rotation and revocation are not yet designed.
- **Freeze attacks:** a compromised server can withhold updates. Signed
  timestamps or manifest expiry could reduce this risk.
- **Certificate revocation:** there is no mechanism yet to revoke a compromised
  vehicle certificate.
- **Local state tampering:** without a hardware root of trust, an attacker who
  controls the host can alter the slots, version state, or trusted public key.
- **Network denial of service:** an attacker can block updates by dropping
  traffic, although the installed firmware continues to run.

## Out of Scope

Physical attacks, side channels, in-vehicle network attacks, container runtime
vulnerabilities, and supply chain compromise before signing.

## References

These sources inform the design. This project does not claim compliance with
them.

- [Uptane](https://uptane.org/)
- [RFC 8032: Edwards-Curve Digital Signature Algorithm](https://www.rfc-editor.org/rfc/rfc8032)
- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- UN Regulation No. 155 (cybersecurity) and No. 156 (software updates)
- ISO/SAE 21434 (road vehicle cybersecurity engineering)
- ISO 24089 (road vehicle software update engineering)
