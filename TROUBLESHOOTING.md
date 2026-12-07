# SKI App — Troubleshooting

- **Double-clicking images in Explorer doesn't open SKI App yet:** Click **Open with ▾ → Settings & Windows File Associations...**, select the formats you want, click **Register Selected**, then click **Open Windows Default Apps** and choose **SKI App**.
- **Camera RAW notes:** RAW files (`CR2`, `CR3`, `NEF`, `ARW`, `DNG`, `RAF`, `RW2`, `ORF`, `SRW`) are decoded via `rawpy` (LibRaw). Newly released camera models not yet supported by the bundled LibRaw version can be switched to `embedded_preview` under **Settings → Camera RAW Mode**.
