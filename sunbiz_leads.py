#!/usr/bin/env python3
"""Filter a Sunbiz daily corporate filings file (yyyymmddc.txt) down to new
home-service businesses in Pasco, Pinellas and Hillsborough counties.

Usage: python3 sunbiz_leads.py FILE [FILE ...] > candidates.json
"""
import json, re, sys

# (name, start position 1-based, length) from the Sunbiz corporate file layout
F = {
    'doc': (1, 12), 'name': (13, 192), 'status': (205, 1), 'ftype': (206, 15),
    'addr1': (221, 42), 'addr2': (263, 42), 'city': (305, 28), 'state': (333, 2), 'zip': (335, 10),
    'maddr1': (347, 42), 'mcity': (431, 28), 'mstate': (459, 2), 'mzip': (461, 10),
    'fdate': (473, 8), 'ra_name': (545, 42), 'ra_type': (587, 1), 'ra_addr': (588, 42),
    'ra_city': (630, 28), 'ra_zip': (660, 9),
}
OFFICER_STARTS = [669, 797, 925, 1053, 1181, 1309]
REC_LEN = 1440


def field(rec, key):
    s, n = F[key]
    return rec[s - 1:s - 1 + n].strip()


# ---- ZIP -> county (approximate; flagged as unverified in output) ----
PASCO = {'33523', '33524', '33525', '33526', '33537', '33539', '33540', '33541', '33542', '33543',
         '33544', '33545', '33574', '33576', '34610', '34637', '34638', '34639', '34652', '34653',
         '34654', '34655', '34656', '34667', '34668', '34669', '34673', '34674', '34679', '34680',
         '34690', '34691', '34692'}
PINELLAS_EXTRA = {'34660', '34677', '34681', '34682', '34683', '34684', '34685', '34688', '34689',
                  '34695', '34697', '34698'}
HILLS = {'33503', '33508', '33509', '33510', '33511', '33527', '33530', '33534', '33547', '33548',
         '33549', '33550', '33558', '33563', '33564', '33565', '33566', '33567', '33568', '33569',
         '33570', '33571', '33572', '33573', '33575', '33578', '33579', '33583', '33584', '33586',
         '33587', '33592', '33594', '33595', '33596', '33598'}
SPLIT = {'33556': 'Hillsborough or Pasco', '33559': 'Pasco or Hillsborough'}


def county_for(z):
    z = (z or '')[:5]
    if z in SPLIT:
        return SPLIT[z], True
    if z in PASCO:
        return 'Pasco', False
    if z.startswith('337') or z in PINELLAS_EXTRA:
        return 'Pinellas', False
    if z.startswith('336') or z in HILLS:
        return 'Hillsborough', False
    return None, False


# ---- Trade detection on the business name ----
# (label, regex, base score, runs a fleet of vans/trucks?)
TRADES = [
    ('HVAC', r'\bHVAC\b|AIR CONDITION|\bA/?C\b|COOLING|HEATING|\bAIR\b(?! ?B ?N ?B)|REFRIGERAT|MECHANICAL|COMFORT (SYSTEMS|SOLUTIONS|AIR)', 6, True),
    ('Plumbing', r'PLUMB|ROOTER|DRAIN|SEPTIC|WATER HEATER', 6, True),
    ('Electrical', r'ELECTRIC(AL|IAN)?\b|\bELECTRIC\b|WIRING', 6, True),
    ('Pest control', r'\bPEST|TERMITE|EXTERMINAT|MOSQUITO|WILDLIFE REMOVAL', 6, True),
    ('Pool service', r'(?<!CAR)\bPOOLS?\b|\bSPAS?\b', 5, True),
    ('Lawn / landscaping', r'LAWN|LANDSCAP|MOWING|TURF|SOD\b|IRRIGATION|SPRINKLER', 5, True),
    ('Tree service', r'\bTREE (SERVICE|CARE|TRIMMING|REMOVAL|EXPERTS)|ARBOR|STUMP', 5, True),
    ('Roofing', r'ROOF', 5, True),
    ('Pressure washing', r'PRESSURE WASH|POWER WASH|SOFT WASH|EXTERIOR CLEAN', 5, True),
    ('Garage door', r'GARAGE DOOR', 5, True),
    ('Appliance repair', r'APPLIANCE', 5, True),
    ('Handyman', r'HANDYMAN|HANDY MAN|HOME REPAIR|PROPERTY MAINTENANCE', 5, True),
    ('Painting', r'PAINTING|PAINTERS?\b', 4, True),
    ('Flooring', r'FLOOR|CARPET|TILE\b|EPOXY', 4, True),
    ('Restoration / mold', r'RESTORATION|WATER DAMAGE|\bMOLD\b|REMEDIATION', 5, True),
    ('Gutters', r'GUTTER', 4, True),
    ('Fencing', r'\bFENC(E|ES|ING)\b', 4, True),
    ('Screen / aluminum', r'SCREEN|ALUMINUM|ENCLOSURE', 4, True),
    ('Pavers / concrete', r'PAVER|CONCRETE|MASONRY|DRIVEWAY|STUCCO', 4, True),
    ('Solar / generators', r'SOLAR|GENERATOR', 4, True),
    ('Windows / glass', r'WINDOW|GLASS|HURRICANE SHUTTER|SHUTTERS?\b', 4, True),
    ('Locksmith', r'LOCKSMITH|\bLOCKS?\b', 4, True),
    ('Junk removal / hauling', r'JUNK|HAULING|DEBRIS|DUMPSTER', 4, True),
    ('Moving', r'MOVING|MOVERS', 4, True),
    ('Cleaning', r'CLEANING|JANITORIAL|\bMAIDS?\b|HOUSEKEEP', 3, True),
    ('Remodeling', r'REMODEL|RENOVAT|KITCHEN|BATH|CABINET|DRYWALL', 3, True),
    ('General contractor', r'CONSTRUCTION|CONTRACTING|CONTRACTORS?\b|BUILDERS?\b', 2, False),
]
TRADES = [(l, re.compile(r), s, f) for l, r, s, f in TRADES]

# Names that suggest something other than a field-service business
NOT_SERVICE = re.compile(r'HOLDINGS?\b|PROPERT(Y|IES)|INVESTMENT|REALTY|REAL ESTATE|CAPITAL|ACQUISITION|'
                         r'VENTURES?\b|TRUST\b|CHURCH|MINISTR|ACADEMY|BEAUTY|\bHAIR\b|SALON|NAIL|LASH|'
                         r'BARBER|RESTAURANT|CAFE|FOOD|TRUCKING|FREIGHT|LOGISTICS|TRANSPORT|AUTO\b|'
                         r'MOTORS?\b|CAR WASH|DETAIL|INSURANCE|MORTGAGE|LENDING|STAFFING|MARKETING|MEDIA|'
                         r'CONSULTING|APPAREL|BOUTIQUE|DESIGNS?\b|ART\b|MUSIC|FILM|STUDIO|FITNESS|AIRBNB|'
                         r'AIRLINES?|AIRCRAFT|AVIATION|AIRPORT')
PO_BOX = re.compile(r'\bP\.? ?O\.? ?BOX\b|\bPMB\b|\bBOX \d')
# Common registered-agent / virtual-office companies (address is not the real shop)
AGENT_CO = re.compile(r'REGISTERED AGENT|CORPORATION SERVICE|\bCT CORP|INCORP|LEGALZOOM|NORTHWEST REG|'
                      r'SUNSHINE CORPORATE|REGISTERED AGENTS|ZENBUSINESS|BIZFILINGS|HARBOR COMPLIANCE|'
                      r'UNITED STATES CORPORATION AGENTS|INC AUTHORITY|SPIEGEL', re.I)


def fmt_date(d):
    d = d.strip()
    if len(d) != 8 or not d.isdigit():
        return d
    if d.startswith(('19', '20')):
        return f'{d[4:6]}/{d[6:8]}/{d[0:4]}'
    return f'{d[0:2]}/{d[2:4]}/{d[4:8]}'


def records(path):
    raw = open(path, 'rb').read().decode('latin-1')
    lines = [l for l in raw.splitlines() if l.strip()]
    if len(lines) <= 1 and len(raw) > REC_LEN * 2:  # no line breaks: fixed-length chunks
        lines = [raw[i:i + REC_LEN] for i in range(0, len(raw), REC_LEN)]
    for l in lines:
        yield l.ljust(REC_LEN)


def officers(rec):
    out = []
    for s in OFFICER_STARTS:
        title = rec[s - 1:s + 3].strip()
        name = rec[s + 4:s + 46].strip()
        if name:
            city = rec[s + 88:s + 116].strip()
            st = rec[s + 116:s + 118].strip()
            z = rec[s + 118:s + 127].strip()
            out.append({'title': title, 'name': name, 'city': city, 'state': st, 'zip': z[:5]})
    return out


def evaluate(rec):
    doc, name = field(rec, 'doc'), field(rec, 'name')
    if not doc or not name:
        return None
    ftype = field(rec, 'ftype').upper()
    status = field(rec, 'status').upper()
    if status and status != 'A':
        return None
    if 'NP' in ftype or 'TRUST' in ftype:  # non-profits, trusts
        return None
    uname = name.upper()

    hits = [t for t in TRADES if t[1].search(uname)]
    if not hits:
        return None
    best = max(hits, key=lambda t: t[2])
    flags = []
    if NOT_SERVICE.search(uname):
        if best[2] < 5:
            return None
        flags.append('Name has non-trade words, trade may be wrong')

    zp = field(rec, 'zip')[:5]
    county, split = county_for(zp)
    used_mail = False
    if not county:
        county, split = county_for(field(rec, 'mzip'))
        used_mail = bool(county)
    if not county:
        return None

    score = best[2] + (2 if best[3] and best[2] >= 5 else 0)
    trade = best[0]
    if best[0] == 'General contractor' or len(hits) > 2:
        flags.append('Trade guessed from name only')
    if best[0] == 'HVAC' and not re.search(r'HVAC|AIR CONDITION|COOLING|HEATING|\bA/?C\b', uname):
        flags.append('HVAC guessed from a loose word (AIR/MECHANICAL/COMFORT)')
        score -= 2

    addr = ' '.join(x for x in [field(rec, 'addr1'), field(rec, 'addr2')] if x)
    ra_name, ra_addr = field(rec, 'ra_name'), field(rec, 'ra_addr')
    flags.append(f'County from ZIP {zp or field(rec, "mzip")[:5]}, not confirmed'
                 + (' (ZIP crosses county line)' if split else ''))
    if used_mail:
        flags.append('Only the mailing address is local; business address is elsewhere')
        score -= 2
    if PO_BOX.search(addr.upper()):
        flags.append('Business address is a PO box or mailbox')
        score -= 1
    if ra_addr and addr and ra_addr.upper()[:20] == addr.upper()[:20] and (
            field(rec, 'ra_type') == 'C' or AGENT_CO.search(ra_name)):
        flags.append('Business address is the registered agent office, real location unknown')
        score -= 2
    if ftype.startswith('FOR'):
        flags.append('Out-of-state company newly registered in FL')
        score += 1
    offs = officers(rec)
    if offs and all(o['state'] and o['state'] != 'FL' for o in offs):
        flags.append('All officers listed outside Florida')
        score -= 1

    return {
        'Document Number': doc,
        'Business Name': name,
        'Filing Date': fmt_date(field(rec, 'fdate')),
        'Filing Type': field(rec, 'ftype'),
        'Trade': trade,
        'Likely County': county,
        'Street Address': addr,
        'City': field(rec, 'city') if not used_mail else field(rec, 'mcity'),
        'ZIP': zp if not used_mail else field(rec, 'mzip')[:5],
        'Registered Agent': ra_name,
        'Officers': '; '.join(f"{o['name']} ({o['title']})" for o in offs),
        'Lead Score': score,
        'Flags': '; '.join(flags),
        'Sunbiz Link': 'https://search.sunbiz.org/Inquiry/CorporationSearch/SearchResults'
                       f'?inquiryType=DocumentNumber&searchTerm={doc}',
    }


def main(paths):
    seen, out = set(), []
    for p in paths:
        for rec in records(p):
            r = evaluate(rec)
            if r and r['Document Number'] not in seen:
                seen.add(r['Document Number'])
                out.append(r)
    out.sort(key=lambda r: -r['Lead Score'])
    json.dump(out, sys.stdout, indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
