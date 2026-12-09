# Kindle Daily Board — Cloudflare sync endpoint

This Worker receives iPhone Shortcuts data and writes the two existing public data files in the GitHub repository.

## Endpoint

`POST https://<your-worker-subdomain>.workers.dev/sync`

Headers:

- `Authorization: Bearer <SYNC_SECRET>`
- `Content-Type: application/json`

Body:

```json
{
  "work": [],
  "birthdays": [],
  "reminders": []
}
```

The Worker:
- Keeps Work and Birthdays calendar events from today through the next 9 days (China Standard Time).
- Keeps all incomplete reminders, including reminders without a due date.
- Writes `data/calendar.json` and `data/reminders.json` using the existing format expected by `tools/generate_board.py`.
- Does not accept or store a GitHub token from the iPhone.

## Configure secrets in Cloudflare

In the Worker dashboard, open **Settings → Variables and Secrets** and add these as encrypted secrets:

1. `GITHUB_TOKEN`: a fine-grained GitHub token scoped only to `sandy6675/kindle-daily-board`, with **Contents: Read and write**.
2. `SYNC_SECRET`: a new long random secret used only by this Worker and the iPhone Shortcut.

Do not put either value in this repository or send either value in chat.

## Deploy

Create a Worker named `kindle-board-sync`, upload `worker.js` (or deploy this folder with Wrangler), configure both secrets, then use the Worker URL with the `/sync` path.

## Important privacy note

The target GitHub repository is public. Calendar event titles and reminder titles written here are publicly readable. Do not send private notes, addresses, phone numbers, or sensitive information.
