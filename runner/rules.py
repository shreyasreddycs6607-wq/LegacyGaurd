"""COBOL's rules for fields, moves, numbers and calls, written once for every language that is not Python.

This file is never run as it stands: runner/polyglot.py writes it out in Java, TypeScript, Go, Rust, C, C++ and C#. It uses a
small part of Python only: whole numbers (int), long whole numbers (big, up to 38 digits), bool, and V, one COBOL value.
translations/_machine.py holds the same rules for Python, with the reasons for each; GnuCOBOL decides what is right for both.

A value V is a field (k 0: at, size, row it of the item table, or -1 for a part of a field), a number (k 1: n, sc decimals; at
and size when it was written with leading zeros), a text (k 2: at, size) or a figurative constant (k 3: size is its character).
All bytes live in M: first what the programs bring with them, then their storage, then a ring for passing values.
"""
# ruff: noqa


def alloc(size: int) -> int:
    global RING
    if RING + size > MEM:
        RING = RING0
    at: int = RING
    RING = RING + size
    return at


def text_at(at: int, size: int) -> V:
    return V(2, at, size, 0 - 1, 0, 0)


def number_of(n: big, sc: int) -> V:
    return V(1, 0, 0, 0 - 1, n, sc)


def num(n: int) -> V:
    return V(1, 0, 0, 0 - 1, n, 0)


def fig(c: int) -> V:
    return V(3, 0, c, 0 - 1, 0, 0)


def num_text(v: V) -> V:
    """A number written with leading zeros, which count when it is used as text, or one too long for an int."""
    n: big = 0
    i: int = 0
    while i < v.size:
        n = n * 10 + (M[v.at + i] - 48)
        i = i + 1
    return V(1, v.at, v.size, 0 - 1, n, 0)


def spaces() -> V:
    return fig(32)


def zeros() -> V:
    return fig(48)


def low_values() -> V:
    return fig(0)


def high_values() -> V:
    return fig(255)


def quotes() -> V:
    return fig(34)


def pow10(k: int) -> big:
    n: big = 1
    i: int = 0
    while i < k:
        n = n * 10
        i = i + 1
    return n


def pow2(k: int) -> big:
    n: big = 1
    i: int = 0
    while i < k:
        n = n * 2
        i = i + 1
    return n


def abs_big(n: big) -> big:
    if n < 0:
        return 0 - n
    return n


def wrap(n: big, m: big) -> big:
    """n modulo m, never below zero."""
    if n >= 0:
        return n % m
    r: big = (0 - n) % m
    if r == 0:
        return r
    return m - r


# the item table

def col(row: int, c: int) -> int:
    return IT[row * 16 + c]


def kind(v: V) -> int:
    if v.k != 0:
        return 0
    if v.it < 0:
        return 88
    return col(v.it, 0)


def is_field_number(v: V) -> bool:
    if v.k != 0 or v.it < 0:
        return False
    k: int = col(v.it, 0)
    return k == 57 or k == 66 or k == 78 or k == 80


def is_number(v: V) -> bool:
    return v.k == 1 or is_field_number(v)


def step() -> None:
    global STEPS
    STEPS = STEPS + 1
    if STEPS > 3000000:
        fatal("The program does not end.")


def field(row: int, move_by: int) -> V:
    step()
    at: int = RC[col(row, 1) * 4] + col(row, 2) + move_by
    size: int = col(row, 3)
    if col(row, 11) >= 0:
        size = col(row, 12) + col(row, 13) * whole(field(PR[CUR * 12] + col(row, 11), 0))
    return V(0, at, size, row, 0, 0)


def f(id: int) -> V:
    return field(PR[CUR * 12] + id, 0)


def f1(id: int, a: V) -> V:
    row: int = PR[CUR * 12] + id
    return field(row, (whole(a) - 1) * col(row, 8))


def f2(id: int, a: V, b: V) -> V:
    row: int = PR[CUR * 12] + id
    return field(row, (whole(a) - 1) * col(row, 8) + (whole(b) - 1) * col(row, 9))


def part(v: V, start: V, size: V) -> V:
    n: int = whole(size)
    if n < 0:
        n = 0
    return V(0, v.at + whole(start) - 1, n, 0 - 1, 0, 0)


def part_from(v: V, start: V) -> V:
    n: int = v.size - whole(start) + 1
    if n < 0:
        n = 0
    return V(0, v.at + whole(start) - 1, n, 0 - 1, 0, 0)


# reading a number

def minus_digit(b: int) -> int:
    if b == 125:
        return 0
    if b >= 74 and b <= 82:
        return b - 73
    return 0 - 1


def plus_digit(b: int) -> int:
    if b == 123:
        return 0
    if b >= 65 and b <= 73:
        return b - 64
    return 0 - 1


def nibble(at: int, i: int) -> int:
    if i % 2 == 0:
        return M[at + i // 2] // 16
    return M[at + i // 2] % 16


def is_negative(v: V) -> bool:
    last: int = M[v.at + v.size - 1]
    if col(v.it, 0) == 80:
        return last % 16 == 13
    return col(v.it, 6) == 1 and minus_digit(last) >= 0


def chars(v: V) -> V:
    """The digits of a DISPLAY or packed number without its sign, whatever its bytes are."""
    digits: int = col(v.it, 4)
    out: int = alloc(digits)
    i: int = 0
    if col(v.it, 0) == 80:
        skip: int = 2 * v.size - 1 - digits
        while i < digits:
            M[out + i] = 48 + nibble(v.at, skip + i)
            i = i + 1
        return text_at(out, digits)
    while i < digits:
        M[out + i] = M[v.at + i]
        i = i + 1
    last: int = M[out + digits - 1]
    if col(v.it, 6) == 1 and last != 32:
        d: int = minus_digit(last)
        if d < 0:
            d = plus_digit(last)
        if d < 0:
            d = last % 16
            if d > 9:
                d = 0
        M[out + digits - 1] = 48 + d
    return text_at(out, digits)


def settle(v: V) -> None:
    """GnuCOBOL takes the sign out of a DISPLAY number to read it and puts it back: a byte that was no sign is one after."""
    if col(v.it, 0) == 57 and col(v.it, 6) == 1:
        last: int = M[v.at + v.size - 1]
        if minus_digit(last) < 0 and plus_digit(last) < 0:
            c: V = chars(v)
            d: int = M[c.at + c.size - 1] - 48
            if d <= 0:
                M[v.at + v.size - 1] = 123
            else:
                M[v.at + v.size - 1] = 64 + d


def unscaled(v: V) -> big:
    k: int = col(v.it, 0)
    n: big = 0
    i: int = 0
    if k == 66 or k == 78:
        while i < v.size:
            if k == 66:
                n = n * 256 + M[v.at + i]
            else:
                n = n * 256 + M[v.at + v.size - 1 - i]
            i = i + 1
        if col(v.it, 6) == 1 and n >= pow2(8 * v.size - 1):
            n = n - pow2(8 * v.size)
        return n
    if k == 80:
        while i < 2 * v.size - 1:
            n = n * 10 + nibble(v.at, i)
            i = i + 1
    else:
        c: V = chars(v)
        while i < c.size:
            n = n * 10 + (M[c.at + i] - 48)
            i = i + 1
    if is_negative(v):
        return 0 - n
    return n


def calculated(v: V) -> big:
    """The number as arithmetic sees it: bytes that are not digits can take it below zero, and 64 bits then wrap around."""
    k: int = col(v.it, 0)
    n: big = 0
    if k == 80 and col(v.it, 4) % 2 == 0:
        n = unscaled(v)
        pad: big = pow10(col(v.it, 4)) * nibble(v.at, 0)
        if is_negative(v):
            return n + pad
        return n - pad
    if k != 57:
        return unscaled(v)
    c: V = chars(v)
    i: int = 0
    while i < c.size - 1 and (M[c.at + i] == 32 or M[c.at + i] == 48):
        i = i + 1
    while i < c.size:
        n = n * 10 + (M[c.at + i] - 48)
        i = i + 1
    settle(v)
    if n < 0:
        n = wrap(n, pow2(64))
    if is_negative(v):
        return 0 - n
    return n


def read_digits(at: int, size: int, digits: int, scale: int) -> None:
    """Text moved to a number, as cob_move reads it. Leaves the number in GOT and its sign in GOTNEG; 0 for other text."""
    global GOT, GOTNEG
    GOT = 0
    GOTNEG = False
    i: int = 0
    while i < size and (M[at + i] == 32 or (M[at + i] >= 9 and M[at + i] <= 13)):
        i = i + 1
    negative: bool = i < size and M[at + i] == 45
    if i < size and (M[at + i] == 45 or M[at + i] == 43):
        i = i + 1
    before: int = 0
    j: int = i
    while j < size and M[at + j] != 46:
        if M[at + j] >= 48 and M[at + j] <= 57:
            before = before + 1
        j = j + 1
    skip: int = before - (digits - scale)
    if skip < 0:
        skip = 0
    before = before - skip
    n: big = 0
    whole_digits: int = 0
    decimals: int = 0
    dots: int = 0
    while i < size:
        if whole_digits >= before and decimals >= scale:
            break
        c: int = M[at + i]
        i = i + 1
        if skip > 0:
            if c >= 48 and c <= 57:
                skip = skip - 1
        elif c >= 48 and c <= 57:
            if dots > 0:
                if decimals < scale:
                    n = n * 10 + (c - 48)
                    decimals = decimals + 1
            else:
                n = n * 10 + (c - 48)
                whole_digits = whole_digits + 1
        elif c == 46:
            dots = dots + 1
            if dots > 1:
                return
        elif c != 32 and c != 44 and (c < 9 or c > 13):
            return
    GOT = n * pow10(scale - decimals)
    GOTNEG = negative


def text_number(v: V) -> V:
    read_digits(v.at, v.size, 38, 19)
    n: big = GOT
    if GOTNEG:
        n = 0 - n
    if n % pow10(19) == 0:
        return number_of(n // pow10(19), 0)
    return number_of(n, 19)


def number(v: V) -> V:
    if v.k == 1:
        return v
    if v.k == 3:
        return num(0)
    if is_field_number(v):
        return number_of(calculated(v), col(v.it, 5))
    return text_number(v)


def value_of(v: V) -> V:
    """The number a comparison and ADD see: a whole number as its bytes are, where a calculation differs."""
    if is_field_number(v) and col(v.it, 5) == 0:
        return number_of(unscaled(v), 0)
    return number(v)


def scaled(v: V, sc: int) -> big:
    """A number with this many decimals; those that do not fit are cut off."""
    if v.sc <= sc:
        return v.n * pow10(sc - v.sc)
    n: big = abs_big(v.n) // pow10(v.sc - sc)
    if v.n < 0:
        return 0 - n
    return n


def whole(v: V) -> int:
    return to_int(scaled(number(v), 0))


# a value as text

def digits_text(n: big, size: int) -> V:
    """The last `size` digits of a number, or all of them when size is 0."""
    m: big = abs_big(n)
    count: int = size
    if size == 0:
        r: big = m
        count = 1
        while r >= 10:
            r = r // 10
            count = count + 1
    out: int = alloc(count)
    i: int = count - 1
    while i >= 0:
        M[out + i] = 48 + to_int(m % 10)
        m = m // 10
        i = i - 1
    return text_at(out, count)


def text_of(v: V) -> V:
    """The bytes a value has as text: the digits of a number, without its sign."""
    if v.k == 2:
        return v
    if v.k == 3:
        at: int = alloc(1)
        M[at] = v.size
        return text_at(at, 1)
    if v.k == 1:
        if v.size > 0:
            return text_at(v.at, v.size)
        if v.sc > 0 and abs_big(v.n) < pow10(v.sc):
            return digits_text(v.n, v.sc + 1)
        return digits_text(v.n, 0)
    if not is_field_number(v):
        return text_at(v.at, v.size)
    k: int = col(v.it, 0)
    if k == 57 or k == 80:
        c: V = chars(v)
        settle(v)
        return c
    return digits_text(unscaled(v), col(v.it, 4))


def raw_of(v: V) -> V:
    if v.k == 0:
        return text_at(v.at, v.size)
    return text_of(v)


def compare_numbers(a: V, b: V) -> int:
    x: big = a.n
    y: big = b.n
    if a.sc < b.sc:
        x = x * pow10(b.sc - a.sc)
    if b.sc < a.sc:
        y = y * pow10(a.sc - b.sc)
    if x < y:
        return 0 - 1
    if x > y:
        return 1
    return 0


def compare(a: V, b: V) -> int:
    """-1, 0 or 1. Two numbers compare by value; anything else as text, the shorter side filled up with spaces."""
    if a.k == 3 and b.k != 3:
        return 0 - compare(b, a)
    x: V = a
    y: V = b
    fill: int = 32
    if b.k == 3:
        if b.size == 48 and is_number(a):
            return compare_numbers(value_of(a), num(0))
        fill = b.size
        if kind(a) == 57:
            x = text_of(a)
        else:
            x = raw_of(a)
        y = text_at(0, 0)
    elif is_number(a) and is_number(b):
        whole_a: bool = a.k == 1 or col(a.it, 5) == 0
        whole_b: bool = b.k == 1 or col(b.it, 5) == 0
        if whole_a and whole_b:
            return compare_numbers(value_of(a), value_of(b))
        return compare_numbers(number(a), number(b))
    else:
        x = text_of(a)
        y = text_of(b)
    size: int = x.size
    if b.k != 3 and y.size > size:
        size = y.size
    i: int = 0
    while i < size:
        p: int = 32
        q: int = fill
        if i < x.size:
            p = M[x.at + i]
        if i < y.size:
            q = M[y.at + i]
        if p < q:
            return 0 - 1
        if p > q:
            return 1
        i = i + 1
    return 0


def eq(a: V, b: V) -> bool:
    return compare(a, b) == 0


def ne(a: V, b: V) -> bool:
    return compare(a, b) != 0


def lt(a: V, b: V) -> bool:
    return compare(a, b) < 0


def le(a: V, b: V) -> bool:
    return compare(a, b) <= 0


def gt(a: V, b: V) -> bool:
    return compare(a, b) > 0


def ge(a: V, b: V) -> bool:
    return compare(a, b) >= 0


def is_digits(at: int, size: int) -> bool:
    i: int = 0
    while i < size:
        if M[at + i] < 48 or M[at + i] > 57:
            return False
        i = i + 1
    return True


def is_numeric(v: V) -> bool:
    if not is_field_number(v):
        return v.size > 0 and is_digits(v.at, v.size)
    k: int = col(v.it, 0)
    if k == 57:
        last: int = M[v.at + v.size - 1]
        if not is_digits(v.at, v.size - 1):
            return False
        if last >= 48 and last <= 57:
            return True
        return col(v.it, 6) == 1 and (minus_digit(last) >= 0 or plus_digit(last) >= 0)
    if k == 80:
        i: int = 0
        while i < 2 * v.size - 1:
            if nibble(v.at, i) > 9:
                return False
            i = i + 1
        sign: int = nibble(v.at, i)
        if col(v.it, 6) == 1:
            return sign == 12 or sign == 13
        return sign == 15
    return True


# storing

def put_raw(t: V, from_: V) -> None:
    """Bytes into a field, from the left, the rest filled with spaces."""
    copy: int = alloc(t.size)
    i: int = 0
    while i < t.size:
        if i < from_.size:
            M[copy + i] = M[from_.at + i]
        else:
            M[copy + i] = 32
        i = i + 1
    i = 0
    while i < t.size:
        M[t.at + i] = M[copy + i]
        i = i + 1


def put(t: V, from_: V) -> None:
    if t.it >= 0 and col(t.it, 7) == 1 and t.size > 0:
        out: int = alloc(t.size)
        i: int = 0
        while i < t.size:
            j: int = from_.size - t.size + i
            if j >= 0:
                M[out + i] = M[from_.at + j]
            else:
                M[out + i] = 32
            i = i + 1
        put_raw(t, text_at(out, t.size))
    else:
        put_raw(t, from_)


def fill_field(t: V, c: int) -> None:
    i: int = 0
    while i < t.size:
        M[t.at + i] = c
        i = i + 1


def store_bits(t: V, n: big) -> None:
    """A binary field keeps the low bits of a number that is too long for it."""
    r: big = wrap(n, pow2(8 * t.size))
    i: int = 0
    while i < t.size:
        b: int = to_int(r % 256)
        r = r // 256
        if col(t.it, 0) == 66:
            M[t.at + t.size - 1 - i] = b
        else:
            M[t.at + i] = b
        i = i + 1


def store_unscaled(t: V, n: big, negative: bool) -> None:
    m: big = abs_big(n)
    k: int = col(t.it, 0)
    signed: bool = col(t.it, 6) == 1
    if k == 66 or k == 78:
        if negative and signed:
            store_bits(t, 0 - m)
        else:
            store_bits(t, m)
        return
    digits: int = col(t.it, 4)
    d: V = digits_text(m, digits)
    i: int = 0
    if k == 80:
        code: int = 15
        if signed:
            code = 12
            if negative:
                code = 13
        fill_field(t, 0)
        M[t.at + t.size - 1] = code
        while i < digits:
            add_nibble(t.at, 2 * t.size - 1 - digits + i, M[d.at + i] - 48)
            i = i + 1
        return
    while i < digits:
        M[t.at + i] = M[d.at + i]
        i = i + 1
    if signed:
        M[t.at + digits - 1] = signed_digit(M[d.at + digits - 1] - 48, negative)


def add_nibble(at: int, i: int, d: int) -> None:
    if i % 2 == 0:
        M[at + i // 2] = (M[at + i // 2] | ((d * 16) & 255)) & 255
    else:
        M[at + i // 2] = (M[at + i // 2] | (d & 255)) & 255


def signed_digit(d: int, negative: bool) -> int:
    if negative:
        if d == 0:
            return 125
        return 73 + d
    if d == 0:
        return 123
    return 64 + d


def shifted(v: V, shift: int, size: int) -> V:
    """Digits moved by the difference in decimals, then cut or filled with zeros on the left to `size`."""
    out: int = alloc(size)
    count: int = v.size + shift
    i: int = 0
    while i < size:
        j: int = count - size + i
        if j < 0:
            M[out + i] = 48
        elif j < v.size:
            M[out + i] = M[v.at + j]
        else:
            M[out + i] = 48
        i = i + 1
    return text_at(out, size)


def move_number(value: V, t: V) -> None:
    k: int = 0
    if is_field_number(value):
        k = col(value.it, 0)
    to: int = col(t.it, 0)
    digits: int = col(t.it, 4)
    scale: int = col(t.it, 5)
    i: int = 0
    if k == to and col(value.it, 4) == digits and col(value.it, 5) == scale and col(value.it, 6) == col(t.it, 6):
        put_raw(t, raw_of(value))
    elif (k == 57 or k == 80) and to == 57:
        a: V = shifted(text_of(value), scale - col(value.it, 5), digits)
        negative: bool = is_negative(value)
        while i < digits:
            if M[a.at + i] == 32:
                M[a.at + i] = 48
            i = i + 1
        if col(t.it, 6) == 1:
            last: int = M[a.at + digits - 1] - 48
            if last < 0 or last > 9:
                last = 0
            M[a.at + digits - 1] = signed_digit(last, negative)
        put_raw(t, a)
    elif k == 57 and to == 80:
        b: V = shifted(text_of(value), scale - col(value.it, 5), digits)
        minus: bool = is_negative(value)
        fill_field(t, 0)
        while i < digits:
            if M[b.at + i] != 32:
                add_nibble(t.at, 2 * t.size - 1 - digits + i, M[b.at + i] - 48)
            i = i + 1
        sign: int = 15
        if col(t.it, 6) == 1:
            sign = 12
            if minus:
                sign = 13
        M[t.at + t.size - 1] = (M[t.at + t.size - 1] & 240) | sign
    elif k == 57 and (to == 66 or to == 78):
        c: V = text_of(value)
        by: int = scale - col(value.it, 5)
        n: big = 0
        while i < c.size + by:
            if i < c.size:
                n = n * 10 + (M[c.at + i] - 48)
            else:
                n = n * 10
            i = i + 1
        if is_negative(value) and col(t.it, 6) == 1:
            n = 0 - n
        store_bits(t, n)
    elif is_number(value):
        store(value, t)
    elif to != 57:
        store(text_number(text_of(value)), t)
    else:
        x: V = text_of(value)
        read_digits(x.at, x.size, digits, scale)
        store_unscaled(t, GOT, GOTNEG)


def is_place(c: int) -> bool:
    return c == 57 or c == 90 or c == 42 or c == 43 or c == 45


def edit(value: V, t: V) -> None:
    """A number through an edited picture: Z, 9, floating + and -, a fixed sign, comma and point."""
    pic: int = col(t.it, 14)
    size: int = col(t.it, 15)
    scale: int = col(t.it, 5)
    places: int = 0
    signs: int = 0
    plus: bool = False
    point: int = 0 - 1
    i: int = 0
    while i < size:
        c: int = M[pic + i]
        if is_place(c):
            places = places + 1
        if c == 43 or c == 45:
            signs = signs + 1
            if c == 43:
                plus = True
        if c == 46:
            point = i
        i = i + 1
    end: int = size
    if signs == 1 and (M[pic + size - 1] == 43 or M[pic + size - 1] == 45):
        end = size - 1  # one sign, at the end
        places = places - 1
    d: V = text_at(0, 0)
    negative: bool = False
    k: int = kind(value)
    if k == 57 or k == 80:
        d = shifted(text_of(value), scale - col(value.it, 5), places)
        negative = is_negative(value)
    else:
        x: V = number(value)
        d = digits_text(scaled(x, scale), places)
        negative = x.n < 0
    if negative:
        negative = False
        i = 0
        while i < places:
            if M[d.at + i] != 48:
                negative = True
            i = i + 1
    sign: int = 32
    if negative:
        sign = 45
    elif plus:
        sign = 43
    out: int = alloc(size)
    j: int = 0
    started: bool = False
    seen: bool = False
    i = 0
    while i < end:
        p: int = M[pic + i]
        if p == 43 or p == 45:
            if M[d.at + j] != 48:
                started = True
            if started and seen:
                M[out + i] = M[d.at + j]
            elif signs > 1:
                M[out + i] = 32
            else:
                M[out + i] = sign
            seen = True
            j = j + 1
        elif is_place(p):
            if M[d.at + j] != 48 or p == 57:
                started = True
            if started:
                M[out + i] = M[d.at + j]
            else:
                M[out + i] = 32
            j = j + 1
        elif p == 44:
            if started:
                M[out + i] = 44
            else:
                M[out + i] = 32
        elif p == 46:
            started = True
            M[out + i] = 46
        elif p == 66:
            M[out + i] = 32
        else:
            M[out + i] = p
        i = i + 1
    if point >= 0:
        i = point + 1
        while i < end:
            if M[out + i] == 32 or M[out + i] == 46 or M[out + i] > 57:
                M[out + i] = 48
            i = i + 1
    if signs > 1:
        i = size - 1
        while i >= 0 and M[out + i] != 32:
            i = i - 1
        if i >= 0:
            M[out + i] = sign
    if end < size:
        M[out + end] = sign
    put_raw(t, text_at(out, size))


def move_to(value: V, t: V) -> None:
    """MOVE value TO t."""
    k: int = kind(t)
    if value.k == 3:
        if value.size == 48 and is_field_number(t):
            store_unscaled(t, 0, False)
        elif value.size == 48 and k == 69:
            edit(num(0), t)
        else:
            fill_field(t, value.size)
    elif k == 71 or kind(value) == 71:
        put(t, raw_of(value))
    elif is_field_number(t):
        move_number(value, t)
    elif k == 69:
        if is_number(value):
            edit(value, t)
        else:
            edit(text_number(text_of(value)), t)
    else:
        put(t, text_of(value))


def store(value: V, t: V) -> None:
    """Keep the result of a calculation: decimals that do not fit are cut off, and so are high digits."""
    x: V = number(value)
    if is_field_number(t):
        n: big = scaled(x, col(t.it, 5))
        store_unscaled(t, n, n < 0)
    else:
        move_to(x, t)


def plus(a: V, b: V) -> V:
    x: V = number(a)
    y: V = number(b)
    if x.sc >= y.sc:
        return number_of(x.n + scaled(y, x.sc), x.sc)
    return number_of(scaled(x, y.sc) + y.n, y.sc)


def minus(a: V, b: V) -> V:
    y: V = number(b)
    return plus(a, number_of(0 - y.n, y.sc))


def times(a: V, b: V) -> V:
    x: V = number(a)
    y: V = number(b)
    return number_of(x.n * y.n, x.sc + y.sc)


def over(a: V, b: V, sc: int) -> V:
    """a / b with sc decimals; the rest is cut off."""
    x: V = number(a)
    y: V = number(b)
    if y.n == 0:
        fatal("division by zero")
    n: big = abs_big(x.n) * pow10(sc + y.sc) // (abs_big(y.n) * pow10(x.sc))
    if (x.n < 0) != (y.n < 0):
        n = 0 - n
    return number_of(n, sc)


def add_to(value: V, t: V) -> None:
    if kind(t) == 80:
        store(plus(value_of(t), value_of(value)), t)
    else:
        store(plus(number(t), value_of(value)), t)


def subtract_from(value: V, t: V) -> None:
    if kind(t) == 80:
        store(minus(value_of(t), value_of(value)), t)
    else:
        store(minus(number(t), value_of(value)), t)


def remainder_of(a: V, b: V) -> V:
    """FUNCTION MOD of whole numbers that are not negative."""
    return number_of(scaled(number(a), 0) % scaled(number(b), 0), 0)


def divide(a: V, b: V, quotient: V, remainder: V) -> None:
    x: V = number(a)
    y: V = number(b)
    if y.n == 0:
        return
    q: V = over(x, y, col(quotient.it, 5))
    store(q, quotient)
    store(minus(x, times(q, y)), remainder)


def initialize(t: V, numbers_only: bool) -> None:
    """INITIALIZE: numbers become zero and text spaces. FILLER and items that REDEFINE others are left alone."""
    if t.it < 0:
        fill_field(t, 32)
        return
    i: int = PR[CUR * 12 + 6]
    while i < PR[CUR * 12 + 7]:
        if NL[i * 3] == t.it:
            row: int = NL[i * 3 + 2]
            e: V = V(0, t.at + NL[i * 3 + 1], col(row, 3), row, 0, 0)
            if is_field_number(e):
                move_to(zeros(), e)
            elif not numbers_only:
                if kind(e) == 69:
                    move_to(zeros(), e)
                else:
                    move_to(spaces(), e)
        i = i + 1


# STRING, UNSTRING, INSPECT and the functions

def starts(at: int, size: int, i: int, v: V) -> bool:
    if v.size == 0 or i + v.size > size:
        return False
    j: int = 0
    while j < v.size:
        if M[at + i + j] != M[v.at + j]:
            return False
        j = j + 1
    return True


def string_begin(t: V) -> None:
    global STAT, STSIZE, STPOS
    STAT = t.at
    STSIZE = t.size
    STPOS = 0


def string_from(t: V, pointer: V) -> None:
    global STPOS
    string_begin(t)
    STPOS = whole(pointer) - 1


def string_add(v: V) -> None:
    global STPOS
    x: V = raw_of(v)
    size: int = x.size
    if STPOS + size > STSIZE:
        size = STSIZE - STPOS
    i: int = 0
    while i < size:
        M[STAT + STPOS + i] = M[x.at + i]
        i = i + 1
    if size > 0:
        STPOS = STPOS + size


def string_until(v: V, stop: V) -> None:
    x: V = raw_of(v)
    y: V = raw_of(stop)
    i: int = 0
    while i < x.size and not starts(x.at, x.size, i, y):
        i = i + 1
    string_add(text_at(x.at, i))


def string_end(pointer: V) -> None:
    store(num(STPOS + 1), pointer)


def unstring_begin(source: V, delimiter: V) -> None:
    global UNAT, UNSIZE, UNSTOP
    UNAT = alloc(source.size)
    UNSIZE = source.size
    i: int = 0
    while i < source.size:
        M[UNAT + i] = M[source.at + i]
        i = i + 1
    x: V = raw_of(delimiter)
    UNSTOP = M[x.at]


def unstring_into(t: V) -> None:
    global UNAT, UNSIZE
    if UNSIZE == 0:
        return
    i: int = 0
    while i < UNSIZE and M[UNAT + i] != UNSTOP:
        i = i + 1
    move_to(text_at(UNAT, i), t)
    if i < UNSIZE:
        i = i + 1
    UNAT = UNAT + i
    UNSIZE = UNSIZE - i


def inspect_begin() -> None:
    global PAIRS
    PAIRS = 0


def inspect_pair(a: V, b: V) -> None:
    """For replacing: a becomes b. For tallying: b is counted in the field a."""
    global PAIRS
    AV[100 + PAIRS * 2] = a
    AV[101 + PAIRS * 2] = b
    PAIRS = PAIRS + 1


def inspect_replace(t: V) -> None:
    i: int = 0
    while i < t.size:
        i = i + replace_at(t, i)


def replace_at(t: V, i: int) -> int:
    p: int = 0
    while p < PAIRS:
        a: V = raw_of(AV[100 + p * 2])
        if starts(t.at, t.size, i, a):
            b: V = raw_of(AV[101 + p * 2])
            j: int = 0
            while j < a.size:
                if b.size == 1:
                    M[t.at + i + j] = M[b.at]
                else:
                    M[t.at + i + j] = M[b.at + j]
                j = j + 1
            return a.size
        p = p + 1
    return 1


def inspect_replace_others(t: V, others: V) -> None:
    c: V = raw_of(others)
    i: int = 0
    while i < t.size:
        p: int = 0
        hit: bool = False
        while p < PAIRS:
            if starts(t.at, t.size, i, raw_of(AV[100 + p * 2])):
                hit = True
            p = p + 1
        if hit:
            i = i + replace_at(t, i)
        else:
            M[t.at + i] = M[c.at]
            i = i + 1


def inspect_tally(source: V) -> None:
    i: int = 0
    while i < source.size:
        p: int = 0
        took: int = 1
        while p < PAIRS:
            x: V = raw_of(AV[101 + p * 2])
            if starts(source.at, source.size, i, x):
                add_to(num(1), AV[100 + p * 2])
                took = x.size
                break
            p = p + 1
        i = i + took


def inspect_convert(t: V, old: V, new: V) -> None:
    a: V = text_of(old)
    b: V = raw_of(new)
    i: int = 0
    while i < t.size:
        j: int = 0
        while j < a.size and M[a.at + j] != M[t.at + i]:
            j = j + 1
        if j < a.size:
            if new.k == 3:
                M[t.at + i] = new.size
            elif j < b.size:
                M[t.at + i] = M[b.at + j]
        i = i + 1


def trim(v: V) -> V:
    x: V = text_of(v)
    a: int = 0
    b: int = x.size
    while a < b and M[x.at + a] == 32:
        a = a + 1
    while b > a and M[x.at + b - 1] == 32:
        b = b - 1
    return text_at(x.at + a, b - a)


def upper(v: V) -> V:
    return shift_case(v, 97, 122, 0 - 32)


def lower(v: V) -> V:
    return shift_case(v, 65, 90, 32)


def shift_case(v: V, low: int, high: int, by: int) -> V:
    x: V = text_of(v)
    out: int = alloc(x.size)
    i: int = 0
    while i < x.size:
        c: int = M[x.at + i]
        if c >= low and c <= high:
            c = c + by
        M[out + i] = c
        i = i + 1
    return text_at(out, x.size)


def length(v: V) -> V:
    if v.k == 0:
        return num(v.size)
    x: V = text_of(v)
    return num(x.size)


def is_char(x: V, i: int, c: int) -> bool:
    return i < x.size and M[x.at + i] == c


def after_spaces(x: V, i: int) -> int:
    j: int = i
    while is_char(x, j, 32):
        j = j + 1
    return j


def read_numval(v: V, money: bool) -> bool:
    """FUNCTION NUMVAL and NUMVAL-C. False when the text is not a number; otherwise it is in GOT, with GOTSC decimals."""
    global GOT, GOTSC
    GOT = 0
    GOTSC = 0
    x: V = trim(v)
    i: int = 0
    negative: bool = is_char(x, 0, 45)
    signed: bool = negative or is_char(x, 0, 43)
    if signed:
        i = 1
    i = after_spaces(x, i)
    if money:
        if is_char(x, i, 36):
            i = i + 1
        i = after_spaces(x, i)
    n: big = 0
    digits: int = 0
    decimals: int = 0
    while i < x.size and ((M[x.at + i] >= 48 and M[x.at + i] <= 57) or (money and M[x.at + i] == 44)):
        if M[x.at + i] != 44:
            n = n * 10 + (M[x.at + i] - 48)
            digits = digits + 1
        i = i + 1
    if is_char(x, i, 46):
        i = i + 1
        while i < x.size and M[x.at + i] >= 48 and M[x.at + i] <= 57:
            n = n * 10 + (M[x.at + i] - 48)
            digits = digits + 1
            decimals = decimals + 1
            i = i + 1
    i = after_spaces(x, i)
    if i < x.size:
        if signed:
            return False
        if is_char(x, i, 45) or is_char(x, i, 43):
            negative = is_char(x, i, 45)
            i = i + 1
        elif (is_char(x, i, 67) or is_char(x, i, 99)) and (is_char(x, i + 1, 82) or is_char(x, i + 1, 114)):
            negative = True
            i = i + 2
        elif (is_char(x, i, 68) or is_char(x, i, 100)) and (is_char(x, i + 1, 66) or is_char(x, i + 1, 98)):
            negative = True
            i = i + 2
    if i < x.size or digits == 0:
        return False
    if negative:
        n = 0 - n
    GOT = n
    GOTSC = decimals
    return True


def numval(v: V) -> V:
    if read_numval(v, False):
        return number_of(GOT, GOTSC)
    return num(0)


def numval_c(v: V) -> V:
    if read_numval(v, True):
        return number_of(GOT, GOTSC)
    return num(0)


def test_numval(v: V) -> V:
    if read_numval(v, False):
        return num(0)
    return num(1)


def test_numval_c(v: V) -> V:
    if read_numval(v, True):
        return num(0)
    return num(1)


def is_leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def month_days(y: int, m: int) -> int:
    if m == 2:
        if is_leap(y):
            return 29
        return 28
    if m == 4 or m == 6 or m == 9 or m == 11:
        return 30
    return 31


def year_days(y: int) -> int:
    """Days from 1 January 1601 to 1 January of this year."""
    p: int = y - 1
    return p * 365 + p // 4 - p // 100 + p // 400 - 584388


def integer_of_date(v: V) -> V:
    n: int = whole(v)
    y: int = n // 10000
    m: int = n // 100 % 100
    d: int = n % 100
    if n < 0 or y < 1 or y > 9999 or m < 1 or m > 12 or d < 1:
        return num(0)
    if d > month_days(y, m):
        return num(0)
    days: int = year_days(y) + d
    i: int = 1
    while i < m:
        days = days + month_days(y, i)
        i = i + 1
    return num(days)


def date_of_integer(v: V) -> V:
    n: int = whole(v)
    y: int = 1601 + n // 366
    while year_days(y + 1) < n:
        y = y + 1
    n = n - year_days(y)
    m: int = 1
    while n > month_days(y, m):
        n = n - month_days(y, m)
        m = m + 1
    return num(y * 10000 + m * 100 + n)


# the pipe to LegacyGuard: files, screens, databases and queues are answered there, as they are for the original

def send_int(n: big, size: int) -> None:
    r: big = wrap(n, pow2(8 * size))
    i: int = 0
    while i < size:
        send_byte(to_int(r % 256))
        r = r // 256
        i = i + 1


def receive_int(size: int) -> big:
    n: big = 0
    k: big = 1
    i: int = 0
    while i < size:
        n = n + k * receive_byte()
        k = k * 256
        i = i + 1
    if n >= pow2(8 * size - 1):
        n = n - pow2(8 * size)
    return n


def type_code(v: V) -> int:
    k: int = kind(v)
    if k == 57:
        return 16
    if k == 66:
        return 17
    if k == 78:
        return 27
    if k == 80:
        return 18
    if k == 69:
        return 36
    if k == 71:
        return 1
    return 33


def call_begin(name: V) -> None:
    global ARGS, NAMEAT
    ARGS = 0
    NAMEAT = name.at
    i: int = 0
    while i < 8:
        if i < name.size:
            send_byte(M[name.at + i])
        else:
            send_byte(0)
        i = i + 1


def call_arg(v: V) -> None:
    global ARGS
    AV[ARGS] = v
    ARGS = ARGS + 1


def call_end() -> int:
    """Sends the parameters, then stores what comes back. The answer says what the program should do next."""
    send_int(ARGS, 4)
    i: int = 0
    while i < ARGS:
        v: V = AV[i]
        x: V = raw_of(v)
        value: big = 0
        scale: int = 0
        if is_field_number(v):
            value = unscaled(v)
        if v.k == 0 and v.it >= 0:
            scale = col(v.it, 5)
        send_int(type_code(v), 4)
        send_int(scale, 4)
        send_int(x.size, 4)
        send_int(value, 8)
        j: int = 0
        while j < x.size:
            send_byte(M[x.at + j])
            j = j + 1
        i = i + 1
    send_flush()
    act: int = to_int(receive_int(4))
    changes: int = to_int(receive_int(4))
    while changes > 0:
        t: V = AV[to_int(receive_int(4)) - 1]
        is_int: int = to_int(receive_int(4))
        size: int = to_int(receive_int(4))
        if is_int == 1:
            n: big = receive_int(8)
            if t.k == 0:
                if is_field_number(t):
                    store_unscaled(t, n, n < 0)
                else:
                    move_to(number_of(n, 0), t)
        else:
            j2: int = 0
            while j2 < size:
                b: int = receive_byte()
                if t.k == 0 and j2 < t.size:
                    M[t.at + j2] = b
                j2 = j2 + 1
        changes = changes - 1
    return act


def call_name(name: V) -> None:
    """CALL: of another translated program when it is loaded, or else of LegacyGuard's stand-in."""
    global CALLEE, ARGS
    CALLEE = PROGS - 1
    while CALLEE > 0 and ne(name, text_at(PR[CALLEE * 12 + 11], 8)):
        CALLEE = CALLEE - 1
    if CALLEE > 0:
        ARGS = 0
    else:
        call_begin(name)


def call_go() -> None:
    if CALLEE > 0:
        if PR[CALLEE * 12 + 10] == 0:
            new_storage(CALLEE)
        start_program(CALLEE)
    else:
        call_end()


def call_exec(act: V) -> None:
    store(num(call_end()), act)


def scratch(size: int) -> V:
    t: V = V(0, alloc(size), size, 0 - 1, 0, 0)
    fill_field(t, 32)
    return t


def call_date_check(date: V, mask: V, result: V) -> None:
    call_begin(txt("CSUTLDTC"))
    call_arg(date)
    call_arg(mask)
    r: V = V(0, result.at, 80, 0 - 1, 0, 0)
    call_arg(r)
    code: int = call_end()
    store(num(code), return_code())


def return_code() -> V:
    return V(0, RCODE, 4, 0, 0, 0)


def current_date() -> V:
    t: V = scratch(21)
    call_begin(txt("CURDATE"))
    call_arg(t)
    call_end()
    return text_at(t.at, 21)


def accept(t: V, source: V) -> None:
    r: V = scratch(80)
    call_begin(txt("ACCEPT"))
    call_arg(source)
    call_arg(r)
    size: int = call_end()
    move_to(text_at(r.at, size), t)


def display(v: V) -> None:
    """One value of a DISPLAY line; display_end finishes the line."""
    x: V = text_at(0, 0)
    if is_field_number(v):
        k: int = col(v.it, 0)
        signed: bool = col(v.it, 6) == 1
        if k == 57:
            x = text_of(v)
            show(x)
            if signed:
                if is_negative(v):
                    show_char(45)
                else:
                    show_char(43)
            return
        n: big = unscaled(v)
        if signed:
            if n < 0:
                show_char(45)
            else:
                show_char(43)
        width: int = 19
        if k == 80:
            width = col(v.it, 4)
        elif v.size == 2:
            width = 5
        elif v.size == 4:
            width = 10
        x = digits_text(n, 0)
        if x.size < width:
            x = digits_text(n, width)
        show(x)
        return
    if v.k == 1 and v.n < 0 and v.size == 0:
        show_char(45)
    show(raw_of(v))


def show_char(c: int) -> None:
    global SHOWN
    if SHOWN < 60000:
        M[LINE0 + SHOWN] = c
        SHOWN = SHOWN + 1


def show(x: V) -> None:
    i: int = 0
    while i < x.size:
        show_char(M[x.at + i])
        i = i + 1


def display_end() -> None:
    global SHOWN
    call_begin(txt("DISPLAY"))
    call_arg(text_at(LINE0, SHOWN))
    SHOWN = 0
    call_end()


def set_status(code: int, status: V) -> None:
    if status.k == 0:
        move_to(digits_text(code, 2), status)


def no_field() -> V:
    return V(2, 0, 0, 0 - 1, 0, 0)


def file_open(dd: V, mode: V, status: V) -> None:
    call_begin(txt("FOPEN"))
    call_arg(dd)
    call_arg(mode)
    set_status(call_end(), status)


def file_read(dd: V, record: V, into: V, status: V) -> bool:
    row: V = scratch(record.size)
    call_begin(txt("FREAD"))
    call_arg(dd)
    call_arg(row)
    return file_got(call_end(), row, record, into, status)


def file_got(code: int, row: V, record: V, into: V, status: V) -> bool:
    if code == 0:
        put_raw(record, row)
        if into.k == 0:
            move_to(record, into)
    set_status(code, status)
    return code == 0


def file_find(dd: V, key: V, record: V, into: V, status: V) -> bool:
    """READ by key."""
    row: V = scratch(record.size)
    call_begin(txt("FFIND"))
    call_arg(dd)
    call_arg(row)
    call_arg(text_at(key.at, key.size))
    return file_got(call_end(), row, record, into, status)


def file_put(how: V, dd: V, record: V, status: V) -> bool:
    call_begin(how)
    call_arg(dd)
    call_arg(text_at(record.at, record.size))
    code: int = call_end()
    set_status(code, status)
    return code == 0


def file_write(dd: V, record: V, status: V) -> bool:
    return file_put(txt("FWRITE"), dd, record, status)


def file_rewrite(dd: V, record: V, status: V) -> bool:
    return file_put(txt("FREWRITE"), dd, record, status)


def file_close(dd: V, status: V) -> None:
    call_begin(txt("FCLOSE"))
    call_arg(dd)
    set_status(call_end(), status)


def abend(code: V) -> None:
    """CEE3ABD, as runner/harness/CEE3ABD.cob stands in for it. The program ends after this."""
    display(txt("CEE3ABD: ABEND CODE "))
    n: big = unscaled(code)
    if n < 0:
        display(txt("-"))
    else:
        display(txt("+"))
    display(digits_text(abs_big(n), 9))
    display_end()
    move_to(num(16), return_code())


def abend_no_code() -> None:
    display(txt("CEE3ABD: ABEND (NO CODE GIVEN)"))
    display_end()
    move_to(num(16), return_code())


# loading the programs' data, and running them

def begin() -> None:
    """Row 0 of the item table is RETURN-CODE, which all programs share."""
    IT[0] = 78
    IT[3] = 4
    IT[4] = 9
    IT[6] = 1
    IT[11] = 0 - 1


def next_word(v: V) -> V:
    """The word at WORDAT in a line of the data table."""
    global WORDAT
    while WORDAT < v.size and M[v.at + WORDAT] == 32:
        WORDAT = WORDAT + 1
    a: int = WORDAT
    while WORDAT < v.size and M[v.at + WORDAT] != 32:
        WORDAT = WORDAT + 1
    return text_at(v.at + a, WORDAT - a)


def next_int(v: V) -> int:
    x: V = next_word(v)
    n: int = 0
    i: int = 0
    if is_char(x, 0, 45):
        i = 1
    while i < x.size:
        n = n * 10 + M[x.at + i] - 48
        i = i + 1
    if is_char(x, 0, 45):
        return 0 - n
    return n


def keep(v: V) -> int:
    """Copies a text to the part of M that stays."""
    global KEPT
    at: int = KEPT
    i: int = 0
    while i < v.size:
        M[at + i] = M[v.at + i]
        i = i + 1
    KEPT = KEPT + v.size
    if KEPT > LINE0:
        fatal("too much data")
    return at


def hex_digit(c: int) -> int:
    if c >= 97:
        return c - 87
    return c - 48


def program_begin(paragraphs: int, name: V) -> None:
    p: int = PROGS * 12
    PR[p + 11] = keep(name)
    PR[p] = ITEMS
    PR[p + 1] = RECS
    PR[p + 2] = paragraphs
    PR[p + 4] = VALUES
    PR[p + 6] = INITS
    PR[p + 8] = USES


def program_end() -> None:
    global PROGS
    p: int = PROGS * 12
    PR[p + 3] = RECS
    PR[p + 5] = VALUES
    PR[p + 7] = INITS
    PR[p + 9] = USES
    PR[p + 10] = 0
    PROGS = PROGS + 1


def program_line(v: V) -> None:
    """One line of a program's data table: R record, I item, V first value, N part of an INITIALIZE, U parameter."""
    global WORDAT, ITEMS, RECS, VALUES, INITS, USES
    WORDAT = 0
    w: V = next_word(v)
    what: int = M[w.at]
    base: int = PR[PROGS * 12]
    recs: int = PR[PROGS * 12 + 1]
    i: int = 0
    if what == 82:
        RC[RECS * 4] = 0
        RC[RECS * 4 + 1] = next_int(v)
        RC[RECS * 4 + 2] = next_int(v)
        RC[RECS * 4 + 3] = recs + next_int(v)
        RECS = RECS + 1
    elif what == 73:
        k: V = next_word(v)
        IT[ITEMS * 16] = M[k.at]
        i = 1
        while i < 14:
            IT[ITEMS * 16 + i] = next_int(v)
            i = i + 1
        IT[ITEMS * 16 + 1] = IT[ITEMS * 16 + 1] + recs
        if IT[ITEMS * 16] == 69:
            pic: V = next_word(v)
            IT[ITEMS * 16 + 14] = keep(pic)
            IT[ITEMS * 16 + 15] = pic.size
        ITEMS = ITEMS + 1
    elif what == 86:
        VL[VALUES * 4] = recs + next_int(v)
        VL[VALUES * 4 + 1] = next_int(v)
        h: V = next_word(v)
        size: int = h.size // 2
        VL[VALUES * 4 + 3] = size
        while i < size:
            M[h.at + i] = hex_digit(M[h.at + 2 * i]) * 16 + hex_digit(M[h.at + 2 * i + 1])
            i = i + 1
        VL[VALUES * 4 + 2] = keep(text_at(h.at, size))
        VALUES = VALUES + 1
    elif what == 78:
        NL[INITS * 3] = base + next_int(v)
        NL[INITS * 3 + 1] = next_int(v)
        NL[INITS * 3 + 2] = base + next_int(v)
        INITS = INITS + 1
    elif what == 85:
        UL[USES] = recs + next_int(v)
        USES = USES + 1


def new_storage(p: int) -> None:
    """Working storage as the program finds it when it starts. EXTERNAL records are shared and set up only once."""
    global STORED
    r: int = PR[p * 12 + 1]
    end: int = PR[p * 12 + 3]
    fresh: int = PR[p * 12 + 10]
    PR[p * 12 + 10] = 1
    while r < end:
        ext: int = RC[r * 4 + 1]
        size: int = RC[r * 4 + 2]
        if ext == 0 - 3:
            RC[r * 4] = RC[RC[r * 4 + 3] * 4]
        elif ext >= 0:
            if EX[ext] == 0:
                EX[ext] = STORED
                STORED = STORED + size
                RC[r * 4] = EX[ext]
                fill_field(V(0, EX[ext], size, 0 - 1, 0, 0), 32)
                first_values(p, r)
            RC[r * 4] = EX[ext]
        elif ext == 0 - 1:
            if fresh == 0:
                RC[r * 4] = STORED
                STORED = STORED + size
            fill_field(V(0, RC[r * 4], size, 0 - 1, 0, 0), 32)
            first_values(p, r)
        if STORED > RING0:
            fatal("too much storage")
        r = r + 1


def first_values(p: int, r: int) -> None:
    i: int = PR[p * 12 + 4]
    while i < PR[p * 12 + 5]:
        if VL[i * 4] == r:
            put_raw(V(0, RC[r * 4] + VL[i * 4 + 1], VL[i * 4 + 3], 0 - 1, 0, 0), text_at(VL[i * 4 + 2], VL[i * 4 + 3]))
        i = i + 1


def start_program(p: int) -> None:
    """Runs a program from its first paragraph on the parameters in AV."""
    global CUR
    i: int = 0
    while PR[p * 12 + 8] + i < PR[p * 12 + 9]:
        if i < ARGS:
            RC[UL[PR[p * 12 + 8] + i] * 4] = AV[i].at
        i = i + 1
    before: int = CUR
    CUR = p
    perform(0, PR[p * 12 + 2] - 1)
    CUR = before


def perform(first: int, last: int) -> int:
    """PERFORM first THRU last. A paragraph answers 0 when it ended, -1 when the program did, or 1 + the paragraph to GO TO."""
    i: int = first
    while True:
        step()
        r: int = paragraph(CUR, i)
        if r < 0:
            return 0 - 1
        if r > 0:
            i = r - 1
        else:
            if i == last:
                return 0
            i = i + 1
        if i >= PR[CUR * 12 + 2]:
            return 0 - 1
    return 0


def go_to(p: int) -> int:
    return p + 1


# the driver (program 0) holds what the screens share; these are its items, in order
def driver_next() -> None:
    call_begin(txt("LGEXEC"))
    i: int = 0
    while i < 12:
        call_arg(f(i))
        i = i + 1
    call_exec(f(12))


def play(p: int, how: int) -> None:
    """One test. how: 1 the program is called once for each screen the test fills in, 2 it runs on its own, 3 it is called for
    each pair of texts the test holds."""
    global CUR, STEPS, STORED, SHOWN, RCODE, ARGS
    STEPS = 0
    SHOWN = 0
    STORED = STORE0
    CUR = 0
    i: int = 0
    while i < PROGS:
        PR[i * 12 + 10] = 0
        i = i + 1
    i = 0
    while i < 16:
        EX[i] = 0
        i = i + 1
    RCODE = STORED
    STORED = STORED + 4
    fill_field(return_code(), 0)
    if how == 1:
        play_screens(p)
        return
    new_storage(p)
    ARGS = 0
    if how == 2:
        start_program(p)
    else:
        play_calls(p)
    call_begin(txt("DONE"))
    call_arg(return_code())
    call_end()


def play_calls(p: int) -> None:
    global STORED
    a: int = STORED
    STORED = STORED + 100
    while True:
        fill_field(V(0, a, 100, 0 - 1, 0, 0), 32)
        call_begin(txt("CALLED"))
        call_arg(return_code())
        call_arg(V(0, a, 20, 0 - 1, 0, 0))
        if call_end() < 1:
            return
        begin_args(a)
        start_program(p)
        call_begin(txt("RESULT"))
        call_arg(return_code())
        call_arg(text_at(a + 20, 80))
        call_end()


def begin_args(a: int) -> None:
    global ARGS
    ARGS = 0
    call_arg(V(0, a, 10, 0 - 1, 0, 0))
    call_arg(V(0, a + 10, 10, 0 - 1, 0, 0))
    call_arg(V(0, a + 20, 80, 0 - 1, 0, 0))


def play_screens(p: int) -> None:
    global ARGS
    new_storage(0)
    driver_next()
    while ne(f(12), num(9)):
        new_storage(p)
        ARGS = 0
        if eq(f(12), num(5)):
            call_arg(f(9))
            call_arg(f(10))
            call_arg(f(11))
            start_program(p)
            move_to(return_code(), f(8))
        else:
            call_arg(f(2))
            start_program(p)
        move_to(txt("NEXT"), f(0))
        driver_next()
    call_begin(txt("DONE"))
    call_arg(f(8))
    call_end()


def serve() -> None:
    """Runs one test after another, until LegacyGuard has no more."""
    while True:
        call_begin(txt("TEST"))
        how: int = call_end()
        if how < 1:
            return
        play(1, how)
