# Cloudflare Deployment

1. Create D1 database:
   `npx wrangler d1 create golden-studio-db`

2. Copy the returned database ID into `wrangler.toml`.

3. Create the bookings table:
   `npx wrangler d1 execute golden-studio-db --remote --file=./worker/schema.sql`

4. Deploy static website and API:
   `npx wrangler pages deploy . --project-name=golden-studio`

5. Bind the D1 database to the Cloudflare Pages project as `DB`.

The public booking API and admin dashboard require D1 plus Pages Functions/Workers. Never commit `bookings.db` or `bookings.json`.
