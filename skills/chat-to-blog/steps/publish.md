The article is in the site's files and nobody can see it yet. Start the site with `npm run dev` in that checkout and look, in both themes and at a phone's width, at the
article, the landing page's writing strip and `/notes`. Then run `node scripts/verify/run.mjs`, which already covers the new article. When another program has port 4321, use
`npm run dev -- --port 4400` and `node scripts/verify/run.mjs all http://localhost:4400`. Open the three pages for the author, and say which address, short name and cover
figure you chose if they didn't.

Committing, merging and deploying are the author's to ask for. If the article goes live on another day, run the same command again with `--date`, so that the page and Moksha
agree. When `draft.md` changes, the same command brings the site up to date and keeps the date.
