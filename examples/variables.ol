| Declarations, locked types, const, and the short forms.

variable x = "abc"
variable y = 1
variable z = 0.5
variable c = true
variable v = null
variable b = {}

| A free variable can change value and type.
x = 5

int variable n = 10
n = 5

const variable k = 15
const int variable m = 5

v count = 5
i v whole = 5
c v title = "abc"
c b v flag = true

f v amount = 8f
f v other = 8.0
f v third = 8.0f
s v label = "abc"
string variable quoted = "this is string like very lang"
str variable single = 'also this is a string'
bool variable off = false
boolean variable on = true
integer variable wholeNumber = 4
table variable bag = {1, 2, label = "bag"}
float variable ratio = .5

variable word = "ABC"
variable line = `this is my {word}`
variable nested = `see {`inner {word}`}`

|>this comment stops before the declaration< variable after = 1 | and this comment does not hide the line above
