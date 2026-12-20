# Living Watercolor Mobile Control V2
A small self-contained mobile page (docs/studio/index.html). No backend subscription, no third-party scripts, no secrets on disk, no automatic video creation. V5 and V6 remain unchanged. Video runs are opt-in and require explicit confirmation.

## Use
1. Open the standalone HTML in a browser, or enable GitHub Pages (main branch /docs folder) once to host it at the repository's Pages site /studio/. Do not use an untrusted HTML preview service.
2. Create a **fine-grained** GitHub personal access token for **Aspmodders1/Living-Watercolor-Cloud only**, with repository **Actions: Read and write**. Choose short expiration, avoid broad repo/account permissions. Enter it in the panel directly — not ChatGPT, a commit, or a script. It is cleared from the password field and kept in JavaScript memory until Disconnect or reload.
3. Select Plan only first, enter screenplay, acknowledge public repository visibility, and Start cloud job. No manual GitHub workflow launch needed.
4. The status card polls the exact workflow run ID, displays completed job steps (not speculative frame percentages), and lists artifacts. Download links open the original GitHub artifact using your signed-in browser session. Recent jobs can recover a run after reopening the panel.

GitHub REST workflow dispatch permits a fine-grained Actions-write token; the client supports both 204/no-content lookup by exact unique run-name and a response containing workflow_run_id. Authorization is sent only to the fixed repo API origin. No token is stored in localStorage, sessionStorage, URL, or the repository; network/HTTP errors are not auto-retried as POST.

Plan-only uses V6 motion preflight plus V7 identity, camera, edit and sound cue planning but does not synthesize or render. Motion-QA uses numerical checks/still poses. Explicit render modes call the V7 renderer; new neural dialogue is experimental and the full V7 movie was not rendered during these tests. Public repo workflows/artifacts must not contain private scripts or credentials. The user remains responsible for entering a scoped token in their own browser; page hosting and individual token access are separate from GitHub Actions API verification.

Testing: node --test mobile-v2/test_client.cjs; browser smoke uses fake token and mocked responses; live-plan-probe dispatches a real **plan-only** job via the runner's short-lived repository token, checks exact run status and lists the artifact. Nothing renders a video in the QA triggers.
