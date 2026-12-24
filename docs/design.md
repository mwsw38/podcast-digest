# Design

The site should read as a printed magazine: white paper, black ink, one red, large Bodoni headlines, Newsreader for reading, Franklin for small labels. All of it lives in `assets/style.css`. `scripts/build_site.py` builds the pages; never edit `site/` by hand.

## Each issue needs
- `cover_story: N` in the frontmatter: which of the four essays leads the cover. Pick the one with the best picture.
- `cover_image` and `cover_caption`: the cover picture with its credit. Use a different picture inside the essay.
- `standfirst_1` to `standfirst_4`: one or two plain sentences per essay, shown on the cover.
- A picture for the cover essay, and ideally one more. Put the file in `images/` and add a line after the first paragraph or two:
  `![What it shows. Artist and source, year.](../images/file.jpg)`
- An essay headline may use one " — ": the part after it becomes the subtitle. Keep the headline under about 8 words.

## Pictures
- A picture must show something the text beside it talks about. Place it directly before that paragraph, never as decoration.
- Only public-domain work (engravings, paintings, old photographs, normally published before 1900) from Project Gutenberg, Wikimedia Commons or a museum's open collection. Check the source page says public domain. Never AI images, stock photos or podcast artwork.
- Name colour pictures `*-colour.jpg`; everything else is treated as black and white and inverted in dark mode. Clean the paper background to white. Keep each file under 250 KB.
- No suitable picture? Leave it out. The cover works without one.

## Never
Rounded cards, shadows, tinted boxes, pills, gradients, emoji, letterspaced capitals, bold phrases inside paragraphs (the site shows them as plain text anyway).
