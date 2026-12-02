# Testing Plumbline on a phone (same Wi-Fi)

This is **temporary, controlled testing on your own local network**. It is not a public deployment: traffic is plain HTTP on your Wi-Fi, protected only by a shared key. Do it on a network you trust (home, not café or campus guest Wi-Fi), and stop the server when you are done.

The web server serves the app and the API from **one port** (default `8000`). There is no separate frontend server to start.

## 1. Build the app (once, or after frontend changes)

```bash
cd web
npm install
npm run build
cd ..
```

## 2. Add an access key to `.env`

Generate a random key:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(24))"
```

Open `.env` in the repo root (it is gitignored) and add one line, using the value you just printed:

```
PLUMBLINE_API_KEY=<the value you printed>
```

Keep the provider settings that are already there (`PLUMBLINE_PROVIDER`, `AIPIPE_TOKEN`, …). Never paste the key into chat, screenshots or commits. You will type it on the phone once.

## 3. Start the server on your network (temporary)

Git Bash:

```bash
PLUMBLINE_HOST=0.0.0.0 uv run --env-file .env plumbline-web
```

PowerShell:

```powershell
$env:PLUMBLINE_HOST = "0.0.0.0"; uv run --env-file .env plumbline-web
```

- Without `PLUMBLINE_API_KEY` the server **refuses** to start on `0.0.0.0`. That is intended.
- The first time, Windows may ask whether Python may accept connections. Allow **Private networks only**, never Public.

## 4. Find the laptop's Wi-Fi address

```powershell
ipconfig
```

Under your **Wi-Fi** adapter, read **IPv4 Address**, for example `192.168.1.23`. Ignore addresses of virtual adapters (vEthernet, VirtualBox, VPN).

## 5. Open the app on the phone

1. Connect the phone to the **same Wi-Fi** as the laptop.
2. Open the browser and go to `http://<laptop IPv4>:8000/app`, for example `http://192.168.1.23:8000/app`.
3. The **Access key** screen appears. Type the key from step 2 and tap **Unlock**. The phone remembers it in that browser.

If the page does not load: check that both devices are on the same network, that the firewall allowed Python on private networks, and that the server window shows it is running.

Campus, office and hotel Wi-Fi often block devices from reaching each other ("client isolation"), even on the same network. If that happens, turn on the **phone's own hotspot**, connect the laptop to it, run `ipconfig` again (the address changes), and use the new address. The traffic then stays between your two devices.

## 6. Run a check

1. Tap **Inspect**.
2. Pick the room (for the test labels: `L3-PR-02` or `L4-PR-01`), or leave it unset and include a room-sign photo.
3. Add a photo with **Camera** or **Gallery**. The test labels are in `test_photos/`: show one on the laptop screen or print it, and photograph it.
4. Tap **Check**. One new photo costs about $0.001–0.003 of model credit (measured: $0.0012 for a test label, $0.0026 for a real nameplate photo).
5. Read the result (PASS, HOLD or REVIEW) and open **Show evidence**.

## 7. Confirm it was stored

Open **History** on the phone. The check is at the top. Open it to see the same evidence. The **Dashboard** counts it too.

## 8. Stop the server

Press **Ctrl+C** in the server window. If you set `PLUMBLINE_HOST` in PowerShell, close that window or run `Remove-Item Env:PLUMBLINE_HOST` so the next start is laptop-only again.

## Notes

- Over plain HTTP on a LAN, some browsers disable `crypto.subtle`. The app still works; only matching a result back to its photo thumbnail in the evidence sheet may be skipped.
- Everyone on the same Wi-Fi who knows the key can use the app and spend model credit. Use a fresh key for each testing session if others share the network.
- Do not use a public tunnel for testing. If you ever need one, set `PLUMBLINE_API_KEY` first: without it the server refuses tunnelled requests.
