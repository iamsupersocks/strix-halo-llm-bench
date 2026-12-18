from slug import slugify
cases = [
    ("Hello World", "hello-world"),
    ("  Électricité & Œuvre  ", "electricite-oeuvre"),
    ("Ça coûte 12,50 € !", "ca-coute-12-50"),
    ("already-a-slug", "already-a-slug"),
    ("Straße im Süden", "strasse-im-suden"),
    ("---a---b---", "a-b"),
    ("", ""),
    ("l'été à Paris", "l-ete-a-paris"),
]
for text, want in cases:
    got = slugify(text)
    assert got == want, f"{text!r}: got {got!r}, want {want!r}"
long = slugify("une phrase vraiment très longue qui dépasse largement la limite fixée pour un slug")
assert len(long) <= 50 and not long.endswith("-"), long
assert long == "une-phrase-vraiment-tres-longue-qui-depasse", long
assert slugify("abcdefghij" * 6) == "abcdefghij" * 5
print("ALL OK")
