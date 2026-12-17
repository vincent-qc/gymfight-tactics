# Personal Google Drive backup

Agents should run `./drive backup` only when local space is running low.
The command checks the filesystem holding `data/` before contacting Google.
It skips at 10 GiB free or more. Below 10 GiB, it allows one successful
backup check every 24 hours across all paths. A partial backup starts the same
cooldown as a full one. Failed attempts can retry immediately.

A skip exits successfully without contacting Drive. Only a verified index or
"No changes" confirms the requested backup was checked. Use `--force` only
for an explicitly requested immediate backup. There is no background schedule,
automatic deletion or model call.

```sh
./drive login                        # first use or expired Google authorization
./drive backup runs                  # incremental backup of data/runs/
./drive backup                       # incremental backup of all data/
./drive backup --force               # manual override of both checks
./drive status                       # check the latest Drive index and pack hashes
./drive restore runs/EXPERIMENT      # restore a missing file or folder under data/
```

Only run on trusted, finished datasets. The script includes non-hidden files
under the selected directory, except symlinks, Python caches and .tmp/.part files.
It preserves data, including evidence and videos. Keep credentials outside data/.
The CLI uses the [Google Cloud CLI](https://docs.cloud.google.com/sdk/gcloud/reference/auth/login)
with `--enable-gdrive-access`. This grants broad Drive access to the Google login.
The script checks that the destination is the configured private folder named
`tft` and only works with its own archive names. It does not set sharing permissions.

The local-only `.drive-tft/config.json` needs the personal account email in
`account`, the existing private tft folder ID in `folder`, and optionally a Python
path compatible with gcloud in `python`. Install gcloud on PATH or under
`~/.local/google-cloud-sdk`. Credentials stay in `~/.config/tft-gcloud`.
Use a single writer per destination, on macOS or Linux with Python 3.9+.

Each run loads the previous index, compares file metadata and hashes new or
changed files. Identical bytes share one ZIP member. A ZIP rolls over after
roughly 96 MiB, so a single large file can exceed that size. The script uses
temporary disk space for one ZIP at a time. Each ZIP and compressed index has a
SHA-256 name and is checked against Drive's returned checksum before success.
Interrupted uploads can be retried by invoking the same command again.
Keep all pack and index objects in place. Old indexes preserve prior versions.
Restores use the latest index and refuse to overwrite existing files.
Local deletions do not propagate to Drive. Backups do not delete local originals
or automatically free disk space. The ZIPs are private but not client-encrypted.
