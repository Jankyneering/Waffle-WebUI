# WebUI visual guide

This guide is generated from `tools/webserial_config.html` by
`tools/render_visual_guide.py`. Do not edit it manually.

Chromium renders the actual HTML, CSS, and JavaScript. No pager is connected.
Release details are fixed demonstration fixtures. No serial, flash, erase, or
settings-write buttons are clicked. Only Firmware Update / Recovery, tab, and
collapsible-card navigation controls are used to select the views.

HTML SHA-256: `2baf3e6f9db68bcbc126301863bd44ed54573df50d2d43724797e881891228a5`.

Regenerate with `python3 tools/render_visual_guide.py`. See the
[development guide](development.md#render-the-visual-guide) for the one-time
browser setup. Use the [complete user guide](user-guide.md) for operating
instructions and safety warnings.

## Connection

![Connection](webui/connection.png)

## Tab views

### 📺 Live

![📺 Live](webui/tab-live.png)

### ⚙️ Settings

![⚙️ Settings](webui/tab-settings.png)

### 🔄 Update

![🔄 Update](webui/tab-update.png)

### 🐛 Debug

![🐛 Debug](webui/tab-console.png)

## Collapsible cards

### ⚙️ Settings

#### 🕒 Time settings

![🕒 Time settings](webui/details-timeSettingsCard.png)

#### 📡 Repeater name sync

![📡 Repeater name sync](webui/details-repeaterSettingsCard.png)

#### 📡 WiFi / DAPNET / ntfy

![📡 WiFi / DAPNET / ntfy](webui/details-wifiHandoverCard.png)

#### POCSAG Addresses (RICs)

![POCSAG Addresses (RICs)](webui/details-pocsagAddressesCard.png)

#### 🔔 RIC notification editor

![🔔 RIC notification editor](webui/details-notificationsCard.png)

### 🔄 Update

#### Emergency local file fallback

![Emergency local file fallback](webui/details-localFilesFallback.png)

### Page footer

#### 🌐 Update WebUI (this browser only)

![🌐 Update WebUI (this browser only)](webui/details-webuiAutoUpdateCard.png)
