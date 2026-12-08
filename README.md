# System Design Cue Cards

One-page revision cards for 30 common system design problems. Each card has:

- the final architecture diagram
- the flows to remember
- key notes and trade-offs
- what to monitor: **RED** metrics for services, **USE** metrics for resources, plus logs and alerts

Read the cards online (GitHub Pages) or download the PDF from the site.

## Repository layout

```
docs/                 Built website (GitHub Pages serves this folder)
  index.html          Card list with a filter box
  guide.html          RED vs USE guide and baseline metrics
  cards/              One page per card
  assets/style.css
  system-design-cue-cards.pdf
src/
  build.py            Builds the website and the PDF
  data1.py            Cards 1-14
  data2.py            Cards 15-28
  data3.py            Cards 29-30
```

## Publish with GitHub Pages

1. Push this repository to GitHub.
2. Open **Settings > Pages**.
3. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
4. Select branch `main` and folder `/docs`, then save.
5. The site appears at `https://<your-username>.github.io/<repo-name>/` after a minute or two.

## Edit or add a card

1. Edit a card in `src/data*.py`. Each card is one Python dict: `title`, `tag`, `nodes`, `edges`, `flows`, `notes`, `red`, `use`, `logs`, and optional `pitch`.
2. Diagram nodes are `id: (column, row, "label", kind)`. Kinds: `client`, `edge`, `svc`, `db`, `cache`, `queue`, `ext`.
3. Edges are `(from, to, "label", style)`. Style `"a"` = async (dashed), `"b"` = arrows on both ends.
4. Rebuild:

```bash
pip install -r requirements.txt
python -m playwright install chromium
python src/build.py
```

The build rewrites everything in `docs/`. To use an installed Chrome instead, set `CHROME_PATH=/path/to/chrome`.

## Disclaimer

Personal study notes. The diagrams and text are simplified for revision and may contain mistakes. Check the details before you rely on them.

## License

The cards (text and diagrams) are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). You can share and adapt them if you give credit. See [LICENSE](LICENSE).
