from csvparse import parse_line
cases = [
    ('a,b,c', ['a', 'b', 'c']),
    ('"x,y",z', ['x,y', 'z']),
    ('"he said ""hi""",2', ['he said "hi"', '2']),
    ('a,,c', ['a', '', 'c']),
    ('a,b,', ['a', 'b', '']),
    ('', ['']),
    ('"",x', ['', 'x']),
    ('1;"2;3";4', ['1', '2;3', '4'], ';'),
]
for case in cases:
    line, want = case[0], case[1]
    sep = case[2] if len(case) > 2 else ","
    got = parse_line(line, sep)
    assert got == want, f"{line!r}: got {got!r}, want {want!r}"
print("ALL OK")
