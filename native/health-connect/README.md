# Somafold Health Connect

Optional Android library (API 26+, Health Connect availability required). The host owns consent and scheduling; the core has no Android dependency.

Use JDK 17+, Android SDK 36 and Gradle 8.11.1. Run `gradle assembleDebug`. Include the module in your host project. The manifest declares four read permissions and provider visibility. Your host must also implement the platform-required permission rationale/privacy policy activities and check `HealthConnectClient.getSdkStatus` before requesting access.

Request `HealthConnectReader.permissions` with the Health Connect permission contract. Then:

```kotlin
val reader = HealthConnectReader(client)
val page = reader.readPage(StepsRecord::class, start, end)
// Save page.json privately, then import with health-connect-json in Somafold.
// Repeat with page.nextPageToken until null, preserving the same interval.
```

The reader checks the relevant grant before every page and supports steps, resting heart rate, RMSSD and sleep sessions/stages. Read windows are bounded by platform permissions and user consent; an empty page is not a zero measurement. Pages may still exceed the server observation limit if a sleep session contains many stages; split such envelopes before importing.

An experimental installable host is included in `host/`. No store listing, physical-device permission validation or hardware accuracy claim is included.

## Incremental synchronization

`HealthConnectSync` now implements a durable snapshot plus Changes-token flow. Use one new Somafold source per record type, issue its scoped upload token, and retain one synchronizer instance per private state directory:

```kotlin
val sync = HealthConnectSync(client, context.noBackupFilesDir)
sync.synchronize(StepsRecord::class, sourceID, URI(serviceURL), scopedToken)
```

The manifest includes INTERNET. The host still owns permission UI, rationale activities, secure token storage and foreground/background scheduling. HTTPS is required outside local development. State files contain records, so keep them in app-private no-backup storage; never put them in shared storage.

A Changes token is obtained before the bounded 29-day snapshot. Pending requests are persisted before upload; exact batches are retried after interruption, with checkpoints advanced only after acknowledgement. Quantity edits and sleep-stage replacements are versioned atomically on the server. Deletes create tombstones; late records cannot resurrect deleted data. Permissions are rechecked before each page and pending upload.

Expired tokens, lost local state against an existing server cursor and conflicts raise `RecoveryRequired`. Stop scheduling that source, disconnect it, explicitly remove its old records if replacing the history, then create a fresh source and scoped token before resnapshotting. Do not silently reset a cursor or infer deletions from a partial read window. Data outside the platform read window cannot be recovered by this library. Device behavior remains unverified until a signed host app is exercised on hardware.

## Installable experimental host

Run `gradle :host:assembleDebug`, then install `host/build/outputs/apk/debug/host-debug.apk` with `adb install -r`. CI also uploads this debug APK; it is not a production release signing identity.

The host maintains one active connection and record type at a time; it does not schedule all four types simultaneously.

Create a source for one supported record type in your Somafold workspace. Enter your HTTPS service URL, source ID and source-scoped upload token, save, grant read access, and select **Sync now**. The host supplies permission rationale/privacy UI and Android Keystore encryption for saved credentials. Pending records remain in private no-backup storage, not separately encrypted.

Saving a connection cancels existing periodic scheduling; explicitly enable it again after reviewing the new source.

Optional periodic sync requires supported background access and a separate grant. WorkManager's 15-minute minimum is not a delivery guarantee. Network errors, HTTP 408/429 and server errors are retried with backoff. Permission and recovery failures require operator attention; inspect status and use manual sync to diagnose. Stop and disconnect cancels scheduling and removes credentials, but retains queued records and existing server data. An in-flight request may finish.

Build, launch, step-read consent, encrypted synthetic connection persistence across restart, background-permission refusal and credential removal on disconnect were checked on an API 35 emulator. No upload was invoked in this UI trial. This does not establish physical-device collection, end-to-end health-record upload, or long-running background reliability. The first host build exposed incompatible library/SDK metadata; AGP 8.10.1, Gradle 8.11.1 and compile SDK 36 resolved it.
