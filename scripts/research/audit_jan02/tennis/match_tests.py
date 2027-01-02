#!/usr/bin/env python3
# Copyright (c) 2025-2026 Noah Dengler. All rights reserved. See LICENSE.
"""Family M (prereg.md): ace rate, points certainty and home country beside the live match blend, walk-forward."""
import json
import os
import pickle
import re
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'tennis_nov13'))
import mtests as MT  # noqa: E402
from base import M, load_rows, live_P  # noqa: E402
import numpy as np  # noqa: E402

ACE_K = 800
HOST = {
    'AU': 'Australian Open|Brisbane|Sydney|Hobart|Adelaide|Great Ocean Road Open|Murray River Open|Yarra Valley Classic|Phillip Island Trophy|Gippsland Trophy|Grampians Trophy|Melbourne',
    'FR': 'Roland Garros|Strasbourg|Marseille|Metz|Montpellier|Lyon|Nice|Paris|Paris Masters|Rouen|Limoges|Courmayeur~',
    'GB': "Wimbledon|Eastbourne|Queen's Club|Birmingham|Nottingham|London",
    'US': 'US Open|Us Open|Indian Wells|Indian Wells Masters|Miami|Miami Masters|Washington|Cincinnati|Cincinnati Masters|Charleston|Winston-Salem|Delray Beach|Memphis|Newport|Houston|Atlanta|New Haven|San Jose|Stanford|San Diego|Dallas|Los Angeles|Cleveland|Austin|New York|Ponte Vedra Beach|Indianapolis|Lexington|Carlsbad|Chicago',
    'CN': 'Beijing|Shanghai|Shanghai Masters|Wuhan|Guangzhou|Shenzhen|Chengdu|Tianjin|Nanchang|Zhuhai|Ningbo|Zhengzhou|Hangzhou|Jiujiang',
    'AE': 'Dubai|Abu Dhabi', 'QA': 'Doha', 'ES': 'Madrid|Madrid Masters|Barcelona|Valencia|Mallorca|Marbella|Gijon|Calvia|Tenerife',
    'JP': 'Tokyo|Osaka|Hiroshima|Japan Open Tokyo', 'IT': 'Rome|Rome Masters|Palermo|Parma|Florence|Naples|Sardinia|Cagliari|Courmayeur',
    'MC': 'Monte Carlo Masters', 'DE': 'Stuttgart|Hamburg|Halle|Munich|Bad Homburg|Berlin|Dusseldorf|Nurnberg|Nuremberg|Cologne',
    'NZ': 'Auckland', 'MX': 'Acapulco|Monterrey|Los Cabos|Guadalajara|Merida', 'CA': 'Canada Masters|Montreal|Toronto|Quebec City|Granby',
    'SE': 'Bastad|Stockholm', 'RU': 'Moscow|St. Petersburg|St Petersburg', 'CO': 'Bogota', 'NL': "s Hertogenbosch|'s Hertogenbosch|Hertogenbosch|'s-Hertogenbosch|s-Hertogenbosch|S-Hertogenbosch|Rotterdam",
    'CH': 'Gstaad|Basel|Geneva|Lausanne|Lugano|Biel', 'PT': 'Estoril|Oeiras', 'AT': 'Vienna|Linz|Kitzbuhel|Bad Gastein', 'AR': 'Buenos Aires|Cordoba',
    'KR': 'Seoul', 'RO': 'Bucharest|Cluj-Napoca|Cluj Napoca|Iasi', 'HR': 'Umag|Zagreb|Bol', 'HU': 'Budapest', 'TR': 'Istanbul|Antalya', 'MY': 'Kuala Lumpur',
    'CZ': 'Prague|Ostrava|Livesport Prague Open', 'LU': 'Luxembourg', 'HK': 'Hong Kong', 'BR': 'Rio de Janeiro|Rio De Janeiro|ATP Rio de Janeiro|Sao Paulo|Florianopolis|Costa Do Sauipe',
    'MA': 'Marrakech|Rabat|Casablanca|Fes', 'UZ': 'Tashkent', 'IN': 'Chennai|Pune', 'CL': 'Santiago|Vina del Mar', 'BE': 'Antwerp|Brussels', 'BG': 'Sofia',
    'TH': 'Pattaya|Bangkok|Hua Hin', 'RS': 'Belgrade', 'AZ': 'Baku', 'SG': 'Singapore', 'PL': 'Katowice|Warsaw|Gdynia', 'SI': 'Portoroz', 'EC': 'Quito',
    'ZA': 'Johannesburg', 'DK': 'Copenhagen', 'TN': 'Monastir', 'KZ': 'Nur-Sultan|Astana|Almaty', 'TW': 'Taipei|Kaohsiung', 'GR': 'Athens', 'EE': 'Tallinn',
    'LV': 'Jurmala', 'IL': 'Tel Aviv', 'BA': 'Banja Luka'}
WHERE = {n: c for c, v in HOST.items() for n in v.split('|') if not n.endswith('~')}


def where(name):
    return WHERE.get(re.sub(r'\s+(\d|125)$', '', (name or '').strip()))


class V(M.Model):
    """the live model, with each player's ace rate (52 weeks) and the points filter's variance written beside it"""
    def __init__(self, P, lag, nat, tn):
        super().__init__(P, lag)
        self.nat, self.tn, self.ac, self.tot = nat, tn, {}, {}

    def ace(self, p, tour, day):
        q = [x for x in self.ac.get(p, ()) if 0 <= day - x[0] <= 364]
        t = self.tot.get(tour, [1, 0])
        mu = t[1] / t[0] if t[0] > 1e4 else (.08 if tour == 'atp' else .04)
        return (sum(x[2] for x in q) + ACE_K * mu) / (sum(x[1] for x in q) + ACE_K)

    def extra(self, r, day, pp):
        a, b, tour = r[7], r[8], r[1]
        xa, xb = self._pt(a, day), self._pt(b, day)
        cert = 1 - (xa[1] + xa[3] + xb[1] + xb[3]) / 4 / self.P['V0']
        h = where(self.tn.get(r[6]))
        home = (self.nat.get(a) == h) - (self.nat.get(b) == h) if h else 0
        return [(self.ace(a, tour, day) - self.ace(b, tour, day)) * 10, M.logit(pp) * cert, float(home)]

    def update(self, r):
        super().update(r)
        if r[10] and r[11]:
            day = M.dnum(r[0], r[4], r[2], r[6])
            for p, s in ((r[7], r[10]), (r[8], r[11])):
                if s[0] > 0:
                    q = self.ac.setdefault(p, [])
                    q.append((day, s[0], s[7]))
                    while q and day - q[0][0] > 400: q.pop(0)
                    t = self.tot.setdefault(r[1], [1, 0]); t[0] += s[0]; t[1] += s[7]


def record():
    rows, players, tn = load_rows()
    m = V(live_P(), M.CM_LAG, {k: (v.get('nat') or '').upper() for k, v in players.items()}, tn)
    M.mark_two_week(rows)
    out = []
    for r in rows:
        m.release(r[0])
        if M.scored(r, 2012 - M.WIN, 2100):
            day = M.dnum(r[0], r[4], r[2], r[6])
            _, pe, pp, gx, cx = m.predict(r[7], r[8], r[1], r[3], day, r[5])
            out.append((r, pe, pp, gx, cx, m.extra(r, day, pp)))
        m.update(r)
    return out


if __name__ == '__main__':
    pk = sys.argv[1] if len(sys.argv) > 1 else None
    if pk and os.path.exists(pk): rec = pickle.load(open(pk, 'rb'))
    else:
        rec = record()
        if pk: pickle.dump(rec, open(pk, 'wb'))
    F, mt = MT.arrays([x[:5] for x in rec]); E = np.array([x[5] for x in rec])
    zb = MT.wf_logit(F, mt); h = mt['y'] >= 2023; tu = (mt['y'] >= 2012) & ~h
    res = {'base': dict(held=round(float(MT.nll(zb[h]).mean()), 5), tune=round(float(MT.nll(zb[tu]).mean()), 5), n=int(h.sum())),
           'home_rows': round(float((E[:, 2] != 0).mean()), 3), 'home_won': round(float((E[E[:, 2] != 0][:, 2] > 0).mean()), 3), 'arms': []}
    atp = (mt['tour'] == 'atp')[:, None]
    arms = {'M1 ace rate': E[:, :1], 'M1 ace rate, ATP only': E[:, :1] * atp, 'M2 points by certainty': E[:, 1:2], 'M3 home country': E[:, 2:3]}
    for k, X in arms.items():
        c = MT.compare(zb, mt, MT.wf_logit(np.hstack([F, X]), mt), mt, k)
        c['ship'] = bool(c['held']['t'] <= -2.45 and c['tune']['d1e4'] < 0 and c['held_better'] >= 3)
        res['arms'].append(c); print(json.dumps({a: b for a, b in c.items() if a != 'seasons'}), c['seasons'])
    print(res['base'], res['home_rows'], res['home_won'])
    json.dump(res, open(os.path.join(HERE, 'match_tests.json'), 'w'), indent=1)
