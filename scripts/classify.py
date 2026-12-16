"""Tag jobs with a role type (from the title) and US regions (from the location strings)."""

import re
ROLE_RULES = [
    ("Quant", r"\bquant|\btrad(er|ing)\b|portfolio|derivative|pricing"),
    ("Product", r"product manage|product owner|program manager|\bapm\b|product analyst"),
    ("Hardware", r"embedded|firmware|fpga|field.programmable|asic|\brtl\b|\bsoc\b|\bdft\b|\bdv\b|vlsi|silicon|semiconductor|analog|circuit|\bpcb\b|electrical|physical design|\bcpu\b|\bgpu\b|systems software|mixed.signal|\bsta\b|memory|yield"),
    ("Software", r"software|developer|\bswe\b|\bsde\b|full.?stack|back.?end|front.?end|devops|\bsre\b|mobile|\bios\b|android|\bweb\b|\bai engineer|\bai\b.*\bengineer"),
    ("AI/ML/Data", r"\bdata\b|machine learning|\bml\b|\bai\b|artificial intelligence|\bllm|deep learning|reinforcement|computer vision|perception|\bnlp\b|research|scientist|analytics|analyst|rater|predoctoral|post.?doc"),
    ("Hardware", r"hardware|mechanical|manufacturing|test|validation|verification|systems engineer|controls?\b|robotics|avionics|optical|photonic|power|technician|physicist|machine builder|integration|architect"),
    ("Software", r"engineer|cloud|security|platform|infrastructure|application|computing|programmer|technical staff|\bsap\b"),
]
ROLE_RULES = [(n, re.compile(p, re.I)) for n, p in ROLE_RULES]
def guess_role(title):
    for name, rx in ROLE_RULES:
        if rx.search(title):
            return name
    return "Other"


US_REGIONS = {
    "Northeast": "CT ME MA NH RI VT NJ NY PA",
    "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD",
    "South": "DE FL GA MD NC SC VA DC WV AL KY MS TN AR LA OK TX",
    "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA",
}
STATE_REGION = {s: r for r, states in US_REGIONS.items() for s in states.split()}
STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC", "washington dc": "DC", "washington, d.c": "DC",
    # common cities that show up without a state
    "nyc": "NY", "sf": "CA", "manhattan": "NY", "brooklyn": "NY", "san francisco": "CA", "bay area": "CA", "silicon valley": "CA",
    "cupertino": "CA", "mountain view": "CA", "palo alto": "CA", "sunnyvale": "CA", "san jose": "CA",
    "los angeles": "CA", "san diego": "CA", "seattle": "WA", "redmond": "WA", "bellevue": "WA", "boston": "MA",
    "cambridge, ma": "MA", "chicago": "IL", "austin": "TX", "dallas": "TX", "houston": "TX", "atlanta": "GA",
    "denver": "CO", "pittsburgh": "PA", "philadelphia": "PA", "miami": "FL", "phoenix": "AZ", "portland": "OR",
}
# longest names first so "west virginia" wins over "virginia"
STATE_NAME_RE = re.compile(r"\b(" + "|".join(sorted(map(re.escape, STATE_NAMES), key=len, reverse=True)) + r")\b", re.I)
STATE_CODE_RE = re.compile(r"\b(" + "|".join(STATE_REGION) + r")\b")  # case-sensitive: "CA", not "ca"
US_RE = re.compile(r"\b(united states|usa|u\.s\.a?|us|america|nationwide)\b", re.I)
INTL_RE = re.compile(
    r"\b(canada|ontario|quebec|british columbia|alberta|toronto|vancouver|montr[eé]al|ottawa|waterloo|"
    r"united kingdom|uk|england|scotland|wales|london|ireland|dublin|india|bengaluru|bangalore|hyderabad|pune|"
    r"germany|france|spain|italy|portugal|netherlands|belgium|switzerland|austria|poland|czechia|czech republic|"
    r"sweden|norway|denmark|finland|romania|bulgaria|hungary|greece|ukraine|belarus|slovakia|serbia|croatia|estonia|"
    r"lithuania|latvia|israel|turkey|uae|dubai|saudi|qatar|egypt|nigeria|kenya|south africa|botswana|morocco|"
    r"china|hong kong|taiwan|japan|tokyo|korea|singapore|malaysia|indonesia|philippines|vietnam|thailand|"
    r"pakistan|bangladesh|sri lanka|australia|new zealand|(?<!new )mexico|brazil|argentina|chile|colombia|peru|"
    r"russia|albania|cuba|bosnia|nepal|luxembourg|slovenia|macedonia|iceland|monaco|guernsey|(?<!new )jersey(?! city)|faroe|andorra|"
    r"svalbard|liechtenstein|san marino|vatican|malta|moldova|isle of man|åland|gibraltar|montenegro|cyprus|jordan|"
    r"palestin\w*|armenia|azerbaijan|bahrain|costa rica|puerto rico|lebanon|emea|apac|latam|europe|worldwide|global|international)\b", re.I)
CA_PROVINCE_RE = re.compile(r",\s*(ON|BC|QC|AB|MB|NS|NB|NL|PE|SK)\b")


def classify_location(loc):
    """Return a set of tags: US regions, 'US', 'Remote', 'International'."""
    tags = set()
    if re.search(r"remote", loc, re.I):
        tags.add("Remote")
    states = {STATE_NAMES[m.lower()] for m in STATE_NAME_RE.findall(loc)} | set(STATE_CODE_RE.findall(loc))
    intl = INTL_RE.search(loc) or CA_PROVINCE_RE.search(loc)
    if intl and not US_RE.search(loc):
        states = set()  # e.g. "Cambridge, United Kingdom", "Toronto, ON"
    if states:
        tags |= {STATE_REGION[s] for s in states} | {"US"}
    elif US_RE.search(loc):
        tags.add("US")
    if intl or (re.search(r"remote in ", loc, re.I) and "US" not in tags):
        tags.add("International")
    return tags


SOURCE_CATEGORIES = {
    "Software": "Software", "Software Engineering": "Software",
    "AI/ML/Data": "AI/ML/Data", "Data Science, AI & Machine Learning": "AI/ML/Data",
    "Hardware": "Hardware", "Hardware Engineering": "Hardware",
    "Product": "Product", "Product Management": "Product",
    "Quant": "Quant", "Quantitative Finance": "Quant",
}


def role_for(title, source_category=None):
    """Use the source's own label when it has one, else guess from the title."""
    return SOURCE_CATEGORIES.get(source_category or "") or guess_role(title)


def regions_for(locations):
    tags = set()
    for loc in locations:
        tags |= classify_location(loc)
    return sorted(tags)
