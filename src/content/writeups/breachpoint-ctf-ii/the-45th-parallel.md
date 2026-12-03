Challenge author: Atlee | Flag format: BREACH{...}

*The 45th commander recently gazed over the Arctic ice, claiming ownership over half the globe on a bespoke digital megaphone built for his unfiltered voice. While thousands amplified the bold proclamation, the secret you seek isn’t found in the original decree. It was whispered back into the void by a single loyalist just as the evening began. Find the hemisphere, parse the digital noise, and secure the breach.*

## TL;DR

The riddle points at Donald Trump’s **“His Hemisphere”** image on Truth Social. The flag is a reply left by the challenge author’s own account, `@atlee1502`. The trap is that Trump posted the **same image twice** — on 20 September 2026 and again on 27 September 2026. Every obvious lead sits under the first post; the flag sits under the second. Truth Social hides replies from logged-out visitors and serves its reply thread from an authenticated `/api/v2/` endpoint, so the thread has to be enumerated from inside a logged-in browser session.

## 1. Reading the riddle

- **Clue:** **Resolution**
- **“The 45th commander”:** Donald Trump, 45th US President
- **“bespoke digital megaphone built for his:** Truth Social — a platform built specifically for him
- unfiltered voice”
- **“gazed over the Arctic ice, claiming:** The “His Hemisphere” image macro: Trump behind a globe showing the Arctic
- **ownership over half the globe”:** Ocean and Greenland
- **“thousands amplified the bold:** 3,532 ReTruths on that post
- proclamation”
- **“not found in the original decree”:** The flag is not in Trump’s own post
- **“a single loyalist”:** One reply, from one account
- **“parse the digital noise”:** Sift through ~1,500 junk replies

## 2. Locating the post

A plain web search for a Trump post about the Arctic and a hemisphere lands on press coverage of a 20 September 2026 image macro captioned **“His Hemisphere”**. The authoritative source is **Trump’s Truth** (`trumpstruth.org`), a public archive of every Truth Social post by @realDonaldTrump, including image descriptions:

```
https://www.trumpstruth.org/statuses/41818
  Posted     2026-09-20, 5:37 PM EDT   (21:37:59 UTC)
  Permalink  https://truthsocial.com/@realDonaldTrump/117305526182125195
  Content    image only, no text
```

Post metrics can be read without an account at all: the Wayback Machine has snapshots of the status API endpoint, archived by a bot that mirrors Trump’s posts.

```
curl -s "https://web.archive.org/web/20260923025111id_/\
https://truthsocial.com/api/v1/statuses/117305526182125195" | gunzip
{ "id": "117305526182125195",
  "created_at": "2026-09-20T21:37:59.879Z",
  "content": "<p></p>",
  "replies_count":   1532,
  "reblogs_count":   3532,
  "favourites_count": 15662 }
```

3,532 reblogs confirms “thousands amplified the bold proclamation”. Good sign we have the right post.

### Aside: Truth Social IDs are timestamps

Truth Social is a Mastodon fork, so status IDs are snowflakes — `id >> 16` is the creation time in epoch milliseconds. This converts any status ID straight to a timestamp, and back again:

```
>>> 117305526182125195 >> 16
1789940279878                      # ms -> 2026-09-20T21:37:59.878Z
                                   # matches created_at exactly
```

## 3. The login wall

Opening the permalink while logged out renders the post itself but **no replies at all** — just a “Continue the conversation / Create Account / Sign In” prompt.

![](/blog/img/breachpoint-ctf-ii/the-45th-parallel-1.png)

> Figure 1 — Logged out: 1,550 replies reported, none rendered.

Worse, the whole domain sits behind a Cloudflare WAF that blocks datacenter egress outright. In the course of solving this, every one of the following failed with a hard 403 or an interactive challenge: `curl`, headless Chrome, the Google Translate proxy, six public CORS proxies, r.jina.ai, microlink, archive.today, and anonymous Save-Page-Now. The Wayback Machine has the SPA shell and the status endpoint but never archived `/context`. There is no way around it: you need a real browser and a real Truth Social account.

## 4. Finding the reply API

With the thread open, DevTools → Network, filter `descendants`, then scroll the comment section. The SPA reveals its own call:

![](/blog/img/breachpoint-ctf-ii/the-45th-parallel-2.png)

> Figure 2 — The request the app makes: /api/v2/, HTTP 200, and an offset-based Link header.

Three details matter, and two of them cost real time:

- The path is `/api/v2/`, **not** `/api/v1/`. The v1 descendants path returns 404 and the v1 `/context` endpoint returns 403.
- It requires `Authorization: Bearer <token>`. Without the header the API answers **404, not 401** — which reads like “wrong URL” and sends you hunting for a different endpoint.
- The response carries `Link: <...?offset=20&sort=trending>; rel="next"` — offset pagination, 20 replies per page.

The bearer token is in the request headers. Rather than copying it by hand every time it rotates, hook the transport. The app uses `XMLHttpRequest`, not `fetch` — hooking `fetch` alone silently captures nothing:

```
const _s = XMLHttpRequest.prototype.setRequestHeader;
XMLHttpRequest.prototype.setRequestHeader = function (k, v) {
  if (/^authorization$/i.test(k))
    window.__tok = String(v).replace(/^Bearer\s+/i, '');
  return _s.apply(this, arguments);
};
// now scroll the comments once -> window.__tok is populated
```

## 5. Enumerating the thread

```
async function pullReplies(ID, sort = 'oldest') {
  const H = { Authorization: 'Bearer ' + window.__tok };
  const base = `/api/v2/statuses/${ID}/context/descendants`;
  let all = [], off = 0;
  for (;;) {
    const r = await fetch(`${base}?sort=${sort}&offset=${off}`, { headers: H });
    if (!r.ok) break;
    const page = await r.json();
    if (!page.length) break;
    all = all.concat(page);
    off += page.length;
  }
  return all;
}
```

Use `sort=oldest` rather than `sort=trending`. Trending ranking shifts while you paginate by offset, so replies can be skipped or duplicated; the oldest-first ordering is stable and lets you prove the enumeration is complete. Here both returned the same 1,516 replies — and a grep for `BREACH` across all of them returned nothing.

## 6. Dead ends

Each of these is a reasonable reading of “parse the digital noise”, and all of them are wrong. Recording them is the point of a writeup:

- **Steganography in reply images.** Every attached image was pulled and checked for data after the JPEG `FFD9` / PNG `IEND` marker, for JPEG `COM` segments, and for PNG `tEXt`/`zTXt` chunks. All clean. Truth Social re-encodes uploads anyway, which would destroy an LSB payload. (Note `static-assets-1.truthsocial.com` is *not* WAF-protected, so media can be fetched with plain curl even when the site cannot.)
- **Zero-width Unicode.** Scanning U+200B–U+200D, U+2060, U+FEFF and the Unicode tag block U+E0000–U+E007F found 1–3 stray characters in five replies — ordinary emoji noise, far too little to carry a flag.
- **Encoded text.** No base64, hex or long binary runs. No ROT13 (`OERNPU`), reversed (`HCAERB`) or base64 (`QlJFQUNI`) form of the word BREACH anywhere in the dataset.
- **Nested replies.** All 1,516 were top-level. Crawling the children of the 204 replies that had any produced 640 more statuses — still nothing. Useful quirk: `/context/descendants` only accepts a *root* status ID; called on a reply ID it returns 401.
- **Freshly created accounts.** Every status object embeds `account.created_at`. One account, `Sh4rm4n0715`, was created at 21:43:06 UTC — five minutes after the post — with 0 followers. Very promising, and a complete red herring: it only ever reblogged.
- **The ReTruth list.** `/api/v1/statuses/<id>/reblogged_by` paginates through all 3,431 reachable rebloggers. No `BREACH` in any handle, display name or bio.

At that point the first post was exhausted: **1,516 + 640 statuses and 3,431 accounts**, all clean.

## 7. The pivot

Back on the archive page for the post, one line is very easy to scroll straight past:

*Image Also posted September 27, 2026*

The same image macro was posted **twice**. The second one is a completely separate status with its own, completely separate reply thread — and nothing in the challenge text says which of the two you are looking at.

```
https://www.trumpstruth.org/statuses/42000
  -> https://truthsocial.com/@realDonaldTrump/117346090177597599
     Posted 2026-09-27, 9:33 PM EDT
```

Running the exact same enumeration against the second status returns 1,138 replies, and the grep hits on the first try:

![](/blog/img/breachpoint-ctf-ii/the-45th-parallel-3.png)

> Figure 3 — Same script, second post: the BREACH match resolves to @atlee1502.

## 8. The flag

```
window.__p2.filter(x => x.account.acct === 'atlee1502')
```

![](/blog/img/breachpoint-ctf-ii/the-45th-parallel-4.png)

> Figure 4 — The planted reply, in full.

```
created_at : 2026-10-02T12:50:41.245Z
url        : https://truthsocial.com/@atlee1502/117371400437540465
content    : <p>BREACH{Y0u_50un6_My_713}</p>
```

The handle `atlee1502` matches the challenge author, **Atlee** — confirmation this is the intended find and not a coincidence.

<p class="flag"><span>Flag</span><code>BREACH{Y0u_50un6_My_713}</code></p>

## 9. Takeaways

- **“Just as the evening began” is a trap if you read it as the reply’s timestamp.** The planted reply was posted on 2 October. The time cue describes the *27 September repost* (21:33, evening), not the comment under it. Anchoring hard on 18:00 EDT under the first post burned the most time in this solve.
- **Check whether your target is unique before you exhaust it.** The archive stated plainly that the image was posted twice. One line, one pivot, whole challenge.
- **A 404 does not always mean “wrong path”.** Truth Social answers unauthenticated API calls with 404 where 401 would be honest. That misdirection cost two separate detours.
- **Archives beat scrapers.** With the site WAF-blocking every non-browser client, `trumpstruth.org` and the Wayback Machine’s archived API responses carried all of the reconnaissance — including the single line that cracked it.
