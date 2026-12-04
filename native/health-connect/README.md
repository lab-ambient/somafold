# Somafold Health Connect

Optional Android library (API 26+, Health Connect availability required). The host owns consent and scheduling; the core has no Android dependency.

Use JDK 17+, Android SDK 35 and Gradle 8.10. Run `gradle assembleDebug`. Include the module in your host project. The manifest declares four read permissions and provider visibility. Your host must also implement the platform-required permission rationale/privacy policy activities and check `HealthConnectClient.getSdkStatus` before requesting access.

Request `HealthConnectReader.permissions` with the Health Connect permission contract. Then:

```kotlin
val reader = HealthConnectReader(client)
val page = reader.readPage(StepsRecord::class, start, end)
// Save page.json privately, then import with health-connect-json in Somafold.
// Repeat with page.nextPageToken until null, preserving the same interval.
```

The reader checks the relevant grant before every page and supports steps, resting heart rate, RMSSD and sleep sessions/stages. Read windows are bounded by platform permissions and user consent; an empty page is not a zero measurement. Pages may still exceed the server observation limit if a sleep session contains many stages; split such envelopes before importing.

This version provides paginated export, not continuous synchronization. It does not persist Health Connect Changes tokens, upload in the background, or reconcile edits and deletions automatically. File imports reject conflicting revisions instead of silently overwriting history. Use canonical versioned sync for a custom continuous connector. Implement and verify token expiry, deletions, stage replacements and durable acknowledgments before enabling automated Android sync.

No Android app, store listing, real-device permission validation or hardware accuracy claim is included.
