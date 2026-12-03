- **Category:** Web / information disclosure (editor swap-file relic)
- Entry point

`http://science-hotnews.nren.tcc/`

- **Root cause:** The administrator fixed the site by hand-editing `wp-config.php` in vim and left the editor's swap file, `.wp-config.php.swp`, served from the web root. The swap file still holds the full configuration, and the flag was placed in one of WordPress's secret-key defines.
- **Skills:** Reading the hint, vim swap-file recovery, WordPress layout knowledge

<p class="flag"><span>Flag</span><code>FLAG{Qdq3-LPjI-UQog-K1Ox}</code></p>

## The brief

Something went wrong with the `science-hotnews.nren.tcc` server and the news site suddenly went offline. The administrator had to fix things manually to bring it back up. The task is to find out whether the administrator left any relics behind. Two hints come with it: everything under `nren.tcc` is reachable only over the event VPN, and — the important one — "Some editors are tools. Others are legends."

That second line is the whole challenge. "Legends" among editors means vi / vim. When vim opens a file it creates a hidden swap file next to it (`.<filename>.swp`), and if the session ends abnormally — a crash, a killed shell, a server that "suddenly went offline" — that swap file is left behind. A sysadmin fixing a broken site by hand is exactly the person who leaves one.

## Step 1 — Identify the site

Over the VPN, the host resolves and turns out to be a WordPress server whose front page is a static "Site under reconstruction" placeholder. Behind it, `index.php` answers with WordPress's "Database

Error" page, so the site really is half-fixed: the maintenance page is up, the application underneath is still broken.

```
$ getent hosts science-hotnews.nren.tcc
2001:db8:7cc::26:62   wp-srv.nren.tcc
$ curl -s http://science-hotnews.nren.tcc/index.php | grep -o '<title>[^<]*'
<title>Database Error
```

WordPress keeps its secrets and its database credentials in one file, `wp-config.php`. That is exactly the file an administrator would be hand-editing to fix a database error — and therefore the file whose swap relic is worth looking for.

## Step 2 — Find the vim swap file

vim names the swap file by hiding the original name and appending `.swp`, in the same directory. For `wp-config.php` that is `.wp-config.php.swp`, sitting in the web root:

```
$ curl -s -o /dev/null -w "%{http_code}\n" \
    http://science-hotnews.nren.tcc/.wp-config.php.swp
200
```

A 200. The relic is right there, served as a static file because the web server has no handler for a `.swp` extension and just hands over the bytes.

## Step 3 — Recover the swap file

A vim swap file is a binary format, not plain text, but vim itself recovers it in one step with `-r`:

```
$ curl -s http://science-hotnews.nren.tcc/.wp-config.php.swp -o wp.swp
$ printf ':w! recovered.php\n:q!\n' | vim -r wp.swp
$ grep -E 'FLAG\{|DB_' recovered.php
```

The recovered file is the full `wp-config.php`. It contains the real database credentials (`wp_admin` / `S3cr3t-db-p4ss!2026` on `db.internal.nren.tcc`), and the flag has been dropped into the `AUTH_KEY` define, where WordPress normally stores a random secret:

```
define( 'DB_NAME', 'wp_recon' );
define( 'DB_USER', 'wp_admin' );
define( 'DB_PASSWORD', 'S3cr3t-db-p4ss!2026' );
define( 'DB_HOST', 'db.internal.nren.tcc' );
...
define( 'AUTH_KEY', 'FLAG{Qdq3-LPjI-UQog-K1Ox}' );
```

<p class="flag"><span>Flag</span><code>FLAG{Qdq3-LPjI-UQog-K1Ox}</code></p>

## Why this works — and the lesson

Editors leave relics. vim's swap files, Emacs's `#file#` and `file~` backups, and the like are created automatically and survive a crashed session. Editing a live file in the web root means those relics are published the moment they are written.

A swap file is the whole file. It is not a fragment — it holds enough state to reconstruct the document completely, credentials and all. Serving one is equivalent to serving the source.

The maintenance page hid the symptom, not the exposure. Dropping a static "under reconstruction" page in front of a broken app makes the site look handled, while the swap file created during the fix stays reachable underneath. The clean-up and the leak were the same action.

> Defender's note. Block dotfiles and editor artefacts at the web server (`.swp`, `.swo`, `.bak`, `~`, `#*#`), never edit files in place inside a document root, and rotate any secret that has ever touched a world- readable file — here the database password and all of WordPress's keys must now be treated as public.
