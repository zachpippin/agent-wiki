# Agent Wiki Scan

iPhone app for [Agent Wiki](https://agentwiki.zachpippin.com). People photograph a manufacturer nameplate, scan a single real product, and submit a USDZ pull request. Verified scans earn points. Points are bragging rights only: no money and no prizes.

## Requirements

- Xcode 16 or later
- iOS 17+
- LiDAR iPhone or iPad for Object Capture. Other devices can browse, identify, and export, and they show a fallback on the scan screen.

## Open and test

```
cd ios
xcodegen generate
xcodebuild -scheme AgentWikiScan -destination 'platform=iOS Simulator,name=iPhone 17' test
```

Unit tests cover catalog parsing, part-number matching, the local score estimate, and submission packaging. UI tests walk the main flow. On the simulator, Object Capture is unavailable, so UI tests load a catalog USDZ fixture after the fallback screen.

## Config

`AgentWikiScan/Resources/Config.plist` holds the site URL, GitHub owner/repo, and `GITHUB_CLIENT_ID`. Leave the client id empty to export a zip through the share sheet. Put only a public OAuth client id in that file. Do not commit a client secret.

GitHub device flow needs an OAuth app with device flow enabled and `public_repo` scope.

## Submission contract

The app follows `docs/SUBMISSIONS.md` and `schema/submission.schema.json`:

```
submissions/<part-slug>/<submission-id>/
  model.usdz
  photos/nameplate.jpg
  meta.json        # part_number, manufacturer, contributor_github, device,
                   # capture_method (object_capture), measured_dims_mm {w,h,d},
                   # created_at, license CC-BY-4.0, sha256 of model.usdz
```

The preview score is a local estimate. CI and maintainer review decide the final score.

## Fonts

Fraunces and IBM Plex are bundled under the SIL Open Font License.
