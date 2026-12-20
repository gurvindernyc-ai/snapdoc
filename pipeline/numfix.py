REPL = [("four hundred and ninety nine","499"),("eighty percent","80%"),("twenty twenty seven","2027"),("Twenty twenty seven","2027"),("twenty nineteen","2019"),("nought point nine five","0.95"),("ten thousand, eight hundred and ninety eight","10,898"),("six thousand metres","6,000 metres"),("nine thousand five hundred and thirty three","9,533"),("nine thousand nine hundred and eighty one","9,981"),
("seven thousand four hundred and thirty four","7,434"),("five thousand eight hundred","5,800"),("two thousand five hundred","2,500"),
("four thousand three hundred","4,300"),("five thousand","5,000"),("six thousand","6,000"),("twenty twenty four","2024"),
("twenty twenty five","2025"),("twenty twenty six","2026"),("ninety eight","98"),("thirty two","32"),("twenty three","23"),
("ten centimetres","10 centimetres"),("seven trenches","7 trenches"),("nineteen","19"),("Kuril Kamchatka","Kuril-Kamchatka"),("single celled","single-celled"),("nineteen forty four","1944"),("nineteen ninety seven","1997"),("nineteen ninety one","1991"),("nineteen seventy seven","1977"),
("nineteen sixty","1960"),("twenty seventeen","2017"),("A R A San Juan","ARA San Juan"),("twelve thousand kilometres","12,000 kilometres"),
("forty four","44"),("nine hundred miles","900 miles"),("two hundred metres","200 metres"),("one thousand metres","1,000 metres"),
("seventy percent","70%"),("four to six kilometres","4 to 6 kilometres"),("eleven kilometres","11 kilometres"),("two kilometres","2 kilometres"),
("twenty kilometres","20 kilometres"),("Galapagos","Galápagos")]
def fix(s):
    for a,b in REPL: s = s.replace(a,b).replace(a.capitalize(), b)
    return s
