# DJ Nifty Sector Launcher

Launch selected NSE stocks from Dhan Charts, grouped into one Ungoogled Chromium
window per sector. Each stock opens in its own tab.

The launcher is **chart-only**. It does not place, modify, or cancel orders.

## Features

- 12 predefined sector groups containing 49 NSE stocks.
- Select sectors interactively or with numbers and ranges, for example `2, 4-7, 9`.
- `all` selects every sector.
- One Chromium window per selected sector, with that sector's stocks in tabs.
- Exact NSE ticker and exchange matching in Dhan's instrument search.
- Uses an existing dedicated Chromium profile, preserving its Dhan login and chart settings.
- Designed to reduce memory pressure by opening only the sectors you select.

## Requirements

Tested in the user's Linux desktop setup with:

- Python 3.10+
- Ungoogled Chromium installed as a Flatpak
- Playwright Python package (pinned in `requirements.txt`)
- `wmctrl`
- `xdotool`
- An X11-compatible desktop session
- A Dhan Charts account/login: <https://charts.dhan.co/>

### Install system dependencies (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y flatpak wmctrl xdotool python3 python3-venv
```

Install Ungoogled Chromium Flatpak if it is not already installed:

```bash
flatpak install flathub io.github.ungoogled_software.ungoogled_chromium
```

## Setup

Clone the repository, then enter it:

```bash
git clone https://github.com/YOUR_GITHUB_USERNAME/dj-nifty-sector-launcher.git
cd dj-nifty-sector-launcher
```

Replace `YOUR_GITHUB_USERNAME` with your GitHub username.

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Make the Chromium launcher executable:

```bash
chmod +x launch_nifty_chromium.sh
```

## Run

### Terminal 1: launch the dedicated Chromium profile

```bash
./launch_nifty_chromium.sh
```

Log in to Dhan Charts if required. Keep this browser running.

The profile is stored at:

```text
~/.var/app/io.github.ungoogled_software.ungoogled_chromium/config/chromium/Nifty50
```

The launcher exposes the local Chrome DevTools Protocol endpoint at:

```text
http://127.0.0.1:9223
```

### Terminal 2: launch the sector selector

```bash
cd ~/dj-nifty-sector-launcher
source .venv/bin/activate
python nifty_sector_launcher.py
```

It prints the sector list and prompts for a selection.

Example:

```text
2, 4-7, 9
```

This selects NIFTY Infra, NIFTY Metal, NIFTY IT, NIFTY Pharma,
NIFTY Consumption, and NIFTY Auto.

You can also pass the selection directly:

```bash
python nifty_sector_launcher.py --sectors "2,4-7,9"
```

Open every sector:

```bash
python nifty_sector_launcher.py --sectors all
```

Preview a selection without changing the browser:

```bash
python nifty_sector_launcher.py --dry-run --sectors "2,9-12"
```

## Sector numbering

| No. | Sector | Stocks |
|---:|---|---:|
| 1 | NIFTY Services Sector | 1 |
| 2 | NIFTY Infra | 7 |
| 3 | NIFTY Energy | 5 |
| 4 | NIFTY Metal | 3 |
| 5 | NIFTY IT | 5 |
| 6 | NIFTY Pharma | 4 |
| 7 | NIFTY Consumption | 4 |
| 8 | NIFTY FMCG | 3 |
| 9 | NIFTY Auto | 5 |
| 10 | FINNIFTY constituents | 6 |
| 11 | NIFTY PSU Bank | 1 |
| 12 | NIFTY Private Bank | 5 |

Total: 49 individual stocks. Index instruments themselves are not opened.

## Configuration

Default CDP endpoint:

```text
http://127.0.0.1:9223
```

Override it if needed:

```bash
python nifty_sector_launcher.py --cdp-url http://127.0.0.1:9223
```

The Chromium profile and CDP port are configured in
`launch_nifty_chromium.sh`. Keep the port bound to localhost; do not expose
remote debugging to a public network.

## Troubleshooting

### Cannot connect to Chromium on port 9223

1. Start Chromium using `./launch_nifty_chromium.sh`.
2. Confirm the browser is still open.
3. Check the endpoint:

```bash
curl -s http://127.0.0.1:9223/json/version
```

### `wmctrl` or `xdotool` not found

```bash
sudo apt install -y wmctrl xdotool
```

### Dhan search does not find a stock

Confirm Dhan Charts is logged in and loaded in the dedicated Nifty50 profile.
The launcher requires an exact NSE ticker match.

### System memory pressure

Select fewer sectors. For example:

```bash
python nifty_sector_launcher.py --sectors "5,6"
```

Each selected stock opens a live chart tab. The launcher intentionally does not
open all 49 charts unless you choose `all`.

## Python dependencies

Python dependencies are pinned in `requirements.txt`. `wmctrl`, `xdotool`,
Flatpak, and Chromium are operating-system dependencies and are not installed
by pip.

## Safety and scope

- Opens chart pages and selects NSE instruments only.
- Does not interact with order-entry controls.
- Does not submit, modify, or cancel orders.
- Uses a dedicated Chromium profile to avoid disturbing the user's regular
  browser profile.
