# Developer ID distribution checklist

The 1.1 installer builds a per-user shell launcher with absolute paths to
a local Python environment and Homebrew tools. It is unsigned. Signing
the launcher alone would leave the external scripts and binaries outside
the signed bundle. This checklist applies to a future standalone release.

## Prepare a release machine

- Use an Apple Developer Program team with a valid Developer ID Application
  certificate and matching private key in the signing keychain. A signed
  flat installer package also needs a Developer ID Installer identity.
- Select a supported Xcode installation. Verify the team identity and tools
  with `security find-identity -v -p codesigning`, `xcrun --find notarytool`
  and `xcrun --find stapler`. Keep identities and credentials out of Git.
- Configure an authorised notarisation profile in Keychain using
  `xcrun notarytool store-credentials`. Keep submission logs private.
  Signing timestamps and notarisation require network access.

## Package and sign

1. Stage a clean, relocatable app with a native launcher, a stable team-owned
   bundle identifier, a version and a unique build number. Include Python,
   Tk, Pillow, SANE, OCR and JPEG dependencies and the required resources.
   Check binary architecture and dependency paths with `file` and `otool -L`.
   Keep writable settings, scans, logs and caches outside the app. Include
   licences and provide corresponding source as appropriate.
2. Follow [Apple's distribution signing guide](https://developer.apple.com/documentation/xcode/creating-distribution-signed-code-for-the-mac/).
   Sign nested libraries, extensions, helpers and frameworks from the inside
   out. Sign the outer app last. Use secure timestamps and hardened runtime
   for executables. Review all entitlements and omit debugging privileges.
   For example, after signing the nested code, set `APP` to the app path and
   `IDENTITY` to the Developer ID Application identity and run these checks.

   ```sh
   codesign --force --options runtime --timestamp --sign "$IDENTITY" "$APP"
   codesign --verify --deep --strict --verbose=2 "$APP"
   codesign --display --verbose=4 "$APP"
   ```

   Check the identifier, authority, team, timestamp and runtime flag.
   Use deep traversal for verification only.
3. For an approved release, follow [Apple's notarisation workflow](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution).
   Archive the signed app in a fresh ZIP with `ditto -c -k --keepParent`.
   Submit that archive with `notarytool` using the Keychain profile and wait
   for **Accepted**. Inspect the submission log. Stop on rejection and consult
   [Apple's troubleshooting guidance](https://developer.apple.com/documentation/Security/resolving-common-notarization-issues).
4. Staple the ticket to the original app and verify Gatekeeper acceptance.

   ```sh
   xcrun stapler staple "$APP"
   xcrun stapler validate "$APP"
   codesign --verify --deep --strict --verbose=2 "$APP"
   spctl --assess --type execute --verbose=4 "$APP"
   ```

5. Create a new distribution ZIP from the stapled app and calculate its
   SHA-256. Test the downloaded archive on a clean Mac without Homebrew
   or build tools. Preserve quarantine, verify the extracted app, and
   confirm Finder launch, offline replay and export with synthetic data.
   Confirm the previous installation and scan history remain intact.
