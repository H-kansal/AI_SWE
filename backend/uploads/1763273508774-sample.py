def safe_divide(a,b):
    if b<0:
        return a//b   # ✅ floor division for negative divisor
    return a/b     # ✅ normal division for non-negative divisor