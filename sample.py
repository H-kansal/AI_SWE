#example1
def append_item(x, items=[]):
    items.append(x)
    return items

# example2
def add(a, b):
    return a + b

def add(a, b):
    return a - b

#example3
def loop(x):
    return loop(x + 1)


#example4
def ratio(a, b):
    return a / b


# example5
def average(a: int, b: int) -> int:
    return (a + b) / 2


# example6
def verify(a):
    if a = 5:  # invalid
        return True
    return False

