# Windows code signing

The Windows workflow can sign `dist/ORBits.exe` with Microsoft Artifact Signing before it uploads the build. Signing is disabled until the Azure account and GitHub settings below are complete. An unsigned build can still run, but Windows may show a SmartScreen warning.

## 1. Set up Microsoft Artifact Signing

In the Azure portal, create an Artifact Signing account and a **Public Trust** certificate profile. Complete Microsoft's identity validation for the publisher. Artifact Signing requires a paid Azure subscription; free, trial, and sponsored subscriptions aren't supported. Check Microsoft's current eligibility and pricing before creating the resource.

Create an Entra app registration for GitHub Actions. Add a federated credential with:

- Issuer: `https://token.actions.githubusercontent.com`
- Subject: `repo:JENSLINJEMZ/Orbix:environment:artifact-signing`
- Audience: `api://AzureADTokenExchange`

Assign that app the **Artifact Signing Certificate Profile Signer** role for the signing account or certificate profile. The account, identity validation, certificate profile, and role assignment must be active before a signing run.

## 2. Configure GitHub Actions

Create the GitHub Actions environment named `artifact-signing` in the repository settings. Add these **secrets** to that environment:

- `AZURE_CLIENT_ID` — Entra app registration's application/client ID
- `AZURE_TENANT_ID` — Entra directory/tenant ID
- `AZURE_SUBSCRIPTION_ID` — Azure subscription ID that owns the signing resource

Add these **variables** to the repository or the `artifact-signing` environment:

- `ARTIFACT_SIGNING_ENABLED` = `true`
- `ARTIFACT_SIGNING_ENDPOINT` — region endpoint shown on the Artifact Signing account, such as `https://eus.codesigning.azure.net/`
- `ARTIFACT_SIGNING_ACCOUNT` — Artifact Signing account name
- `ARTIFACT_SIGNING_PROFILE` — Public Trust certificate profile name

The signing workflow runs for `v*` tags and manual runs. It signs and verifies the executable before uploading the `ORBits-Windows` artifact. If signing is enabled but authentication or signing fails, the workflow fails instead of uploading an unsigned executable. With signing disabled, it reports that the uploaded build is unsigned.

## 3. Release the signed executable

After the GitHub Actions run succeeds, download `ORBits-Windows` and use that signed `ORBits.exe` for the GitHub release. Do not use a local `build.ps1` output for distribution unless you sign it separately.

Signing identifies the verified publisher and protects the executable from undetected modification. It cannot guarantee SmartScreen warnings disappear immediately; Microsoft says SmartScreen reputation builds as the signed file gains sufficient download history. See [SmartScreen reputation for Windows app developers](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) and [Microsoft Artifact Signing](https://learn.microsoft.com/en-us/azure/artifact-signing/overview).
