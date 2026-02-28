# TODO: add spaces between words for better word separation for the kids
import yaml

with open("book.yaml") as f:
    book = yaml.safe_load(f)
# All letters a-z
letters = "abcdefghijklmnñopqrstuvwxyz"
new_pages = []
letter_idx = 0
for page in book["pages"]:
    if page.get("type") == "text_only":
        # Check if it already has paragraphs structure
        if "paragraphs" not in page:
            # Get the text
            text = page.get("text", "")
            letter = letters[letter_idx]

            # Convert to paragraphs format with the letter pattern
            page["paragraphs"] = [
                {
                    "text": text,
                    "font": "fonts/Escolar_G.TTF",
                    "font_size": 40,
                    "preserve_spaces": True,
                    "text_color": [40, 30, 20],
                },
                {
                    "text": {letter},
                    "font": "fonts/Escolar_G.TTF",
                    "font_size": 500,
                    "text_color": [40, 30, 20],
                },
                {
                    "text": f"\n\n{letter} {letter}           ",
                    "font": "fonts/ColeCarreira.ttf",
                    "font_size": 260,
                },
            ]
            # Remove the old text field
            if "text" in page:
                del page["text"]
            letter_idx += 1

    new_pages.append(page)
book["pages"] = new_pages
with open("book.yaml", "w") as f:
    yaml.dump(book, f, allow_unicode=True, sort_keys=False, default_flow_style=False)
print(f"Updated {letter_idx} pages with letter pattern")
print(f"Letters used: {letters[:letter_idx]}")
