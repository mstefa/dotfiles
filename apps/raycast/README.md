# Raycast configuration

You can restore your Raycast setup from the exported data in this directory.
Quicklinks, snippets, and an installed-extension inventory are versioned as
readable JSON. The full encrypted export stays in the Git-ignored `private/`
directory because Raycast includes chats, notes, and clipboard history alongside
settings, aliases, hotkeys, and installed extensions.

## Saved content

The initial export was created with Raycast 2.9.0.0 on October 23, 2026.

| File | Contents | Git handling |
| --- | --- | --- |
| `exports/quicklinks.json` | 2 Quicklinks | Versioned |
| `exports/snippets.json` | 4 snippets, with original names and keywords | Versioned |
| `extensions.json` | 6 installed Store extensions | Versioned inventory |
| `scripts/` | Directory for future custom Script Commands | Versioned |
| `private/settings.rayconfig` | Full encrypted Raycast snapshot | Ignored |
| `private/manifest.json` | Snapshot hash, version, date, and counts | Ignored |

Raycast showed no configured Script Command folders at export time, so there
were no custom scripts to migrate. Store extension code, account tokens, caches,
and live databases remain managed by Raycast.

## Restore settings, aliases, hotkeys, and extensions

The private snapshot is local to this checkout. A fresh Git clone doesn't
contain it, so transfer it through your private backup storage separately.

1. Install Raycast and copy your private snapshot to the new machine.
2. Run **Import Settings & Data** in Raycast.
3. Choose `private/settings.rayconfig` and enter your existing export passphrase.
4. Select **Settings, Aliases & Hotkeys** and **Extensions installed from the
   Store**, plus any other categories you intend to restore.

The export passphrase isn't stored in this repository. Imports use Raycast's
native flow; no live configuration directories are symlinked or replaced.
Authentication for individual extensions may need to be completed separately.

## Restore Quicklinks and snippets

Use the standalone JSON files to restore these items without importing the full
snapshot:

1. Run **Import Quicklinks** and select `exports/quicklinks.json`.
2. Run **Import Snippets** and select `exports/snippets.json`.

`extensions.json` is a readable inventory, not an import file. You can use it
to reinstall extensions manually when the private snapshot isn't available.

## Add custom Script Commands

Keep future custom scripts in this directory's `scripts/` folder, then add that
folder under Raycast **Settings → Script Commands → Script Folders**. Raycast
discovers scripts from registered folders. Review scripts before running them
and keep credentials in local environment files or credential storage.

## Refresh the exports

Refresh the files explicitly after changing your Raycast setup:

1. Run **Export Quicklinks** and replace `exports/quicklinks.json`.
2. Run **Export Snippets** and replace `exports/snippets.json`.
3. Run **Export Settings & Data**, choose `private/`, and retain the new
   `.rayconfig` as `private/settings.rayconfig`.
4. Update `extensions.json` when you install or remove a Store extension.
5. Review the JSON diff for private information or credentials before committing.

Keep a copy of `private/` in your private backup storage. The ignored local
snapshot provides recovery on this machine; Git alone doesn't back it up.

## Sources

Raycast documents the supported export, import, and script registration flows:

- [Import and export](https://manual.raycast.com/import-export)
- [Script Commands](https://manual.raycast.com/script-commands)
