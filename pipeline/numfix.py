REPL = [("nineteen forty four","1944"),("nineteen ninety seven","1997"),("nineteen ninety one","1991"),("nineteen seventy seven","1977"),
("nineteen sixty","1960"),("twenty seventeen","2017"),("A R A San Juan","ARA San Juan"),("twelve thousand kilometres","12,000 kilometres"),
("forty four","44"),("nine hundred miles","900 miles"),("two hundred metres","200 metres"),("one thousand metres","1,000 metres"),
("seventy percent","70%"),("four to six kilometres","4 to 6 kilometres"),("eleven kilometres","11 kilometres"),("two kilometres","2 kilometres"),
("twenty kilometres","20 kilometres"),("Galapagos","Galápagos")]
def fix(s):
    for a,b in REPL: s = s.replace(a,b).replace(a.capitalize(), b)
    return s
