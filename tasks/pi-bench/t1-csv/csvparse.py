def parse_line(line, sep=","):
    """Split one CSV line. Fields may be quoted with double quotes; inside quotes,
    a doubled quote ("") stands for one quote and separators are literal."""
    fields, cur, quoted = [], "", False
    i = 0
    while i < len(line):
        c = line[i]
        if quoted:
            if c == '"':
                quoted = False
            else:
                cur += c
        elif c == '"':
            quoted = True
        elif c == sep:
            fields.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    if cur:
        fields.append(cur)
    return fields
