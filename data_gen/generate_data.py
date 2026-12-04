#!/usr/bin/env python3
"""Generate the random data for the meal-kit database.

Our real datasets (USDA FoodData Central and RecipeNLG) cover Recipe,
Food_Item and Contains. This script generates every other table:

    Distribution_Center, Employee, Plan, Users, Dietary_Restriction,
    User_Restriction, Excludes, Available, Subscription, Payment, Orders

It writes one CSV per generated table to data/generated/. The random seed
is fixed, so everyone who runs it gets exactly the same data.

Three of the tables point at the real data: Orders and Available store
recipeIDs, and Excludes stores itemIDs. Those three are only made when the
real Recipe, Food_Item and Contains CSVs are there: data/final/ (the full real
data, not in git) if it exists, else data/real/ (small stand-ins, in git).

Two optional files next to them change how the three are made:
  menu.csv      recipeIDs that may go on the menu. Available, and so Orders,
                use only these (the recipes whose nutrition data is complete).
                Without it every recipe can be on the menu.
  excludes.csv  restrictionID,itemID rows (IDs DR01-DR08 as in RESTRICTIONS),
                used as Excludes instead of the keyword rules below.
Without them the script still makes the other 8 tables and skips those 3.
Add the real CSVs later and run it again: the 8 tables come out the same,
and the 3 missing ones are added.

    python data_gen/generate_data.py

Run with --help for the options.
"""

import argparse
import csv
import random
import re
import sys
from array import array
from bisect import bisect
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Fixed lookup data
# ---------------------------------------------------------------------------

# centerID, name, state, states it delivers to
CENTERS = [
    ("DC01", "Chicago Distribution Center", "IL", ["IL", "WI", "IN", "MI", "MN", "IA", "MO"]),
    ("DC02", "Newark Distribution Center", "NJ", ["NJ", "NY", "PA", "CT", "MA", "MD"]),
    ("DC03", "Atlanta Distribution Center", "GA", ["GA", "FL", "NC", "SC", "TN"]),
    ("DC04", "Dallas Distribution Center", "TX", ["TX", "OK", "LA", "AR"]),
    ("DC05", "Denver Distribution Center", "CO", ["CO", "UT", "AZ", "NM"]),
    ("DC06", "Los Angeles Distribution Center", "CA", ["CA", "NV"]),
    ("DC07", "Seattle Distribution Center", "WA", ["WA", "OR", "ID"]),
    ("DC08", "Columbus Distribution Center", "OH", ["OH", "KY", "WV"]),
]

# Share of customers per state (roughly by population; Illinois boosted to
# about 20% because the company started in Chicago and query 1 is about IL).
STATE_WEIGHTS = {
    "IL": 72, "WI": 6, "IN": 7, "MI": 10, "MN": 6, "IA": 3, "MO": 6,
    "NJ": 9, "NY": 20, "PA": 13, "CT": 4, "MA": 7, "MD": 6,
    "GA": 11, "FL": 22, "NC": 11, "SC": 5, "TN": 7,
    "TX": 30, "OK": 4, "LA": 5, "AR": 3,
    "CO": 6, "UT": 3, "AZ": 7, "NM": 2,
    "CA": 39, "NV": 3,
    "WA": 8, "OR": 4, "ID": 2,
    "OH": 12, "KY": 5, "WV": 2,
}

CITIES = {
    "IL": ["Chicago", "Chicago", "Chicago", "Evanston", "Naperville", "Aurora", "Joliet",
           "Oak Park", "Schaumburg", "Rockford", "Peoria", "Springfield", "Champaign"],
    "WI": ["Milwaukee", "Madison", "Green Bay", "Kenosha"],
    "IN": ["Indianapolis", "Fort Wayne", "Bloomington", "South Bend"],
    "MI": ["Detroit", "Ann Arbor", "Grand Rapids", "Lansing"],
    "MN": ["Minneapolis", "Saint Paul", "Rochester", "Duluth"],
    "IA": ["Des Moines", "Cedar Rapids", "Iowa City"],
    "MO": ["St. Louis", "Kansas City", "Columbia", "Springfield"],
    "NJ": ["Newark", "Jersey City", "Hoboken", "Princeton", "Trenton"],
    "NY": ["New York", "New York", "Brooklyn", "Buffalo", "Rochester", "Albany"],
    "PA": ["Philadelphia", "Pittsburgh", "Allentown", "Harrisburg"],
    "CT": ["Hartford", "New Haven", "Stamford"],
    "MA": ["Boston", "Cambridge", "Worcester", "Somerville"],
    "MD": ["Baltimore", "Annapolis", "Rockville", "Silver Spring"],
    "GA": ["Atlanta", "Savannah", "Athens", "Decatur"],
    "FL": ["Miami", "Orlando", "Tampa", "Jacksonville", "Tallahassee"],
    "NC": ["Charlotte", "Raleigh", "Durham", "Asheville"],
    "SC": ["Charleston", "Columbia", "Greenville"],
    "TN": ["Nashville", "Memphis", "Knoxville", "Chattanooga"],
    "TX": ["Dallas", "Houston", "Austin", "San Antonio", "Fort Worth", "Plano"],
    "OK": ["Oklahoma City", "Tulsa", "Norman"],
    "LA": ["New Orleans", "Baton Rouge", "Lafayette"],
    "AR": ["Little Rock", "Fayetteville", "Bentonville"],
    "CO": ["Denver", "Boulder", "Colorado Springs", "Fort Collins"],
    "UT": ["Salt Lake City", "Provo", "Ogden"],
    "AZ": ["Phoenix", "Tucson", "Scottsdale", "Tempe"],
    "NM": ["Albuquerque", "Santa Fe", "Las Cruces"],
    "CA": ["Los Angeles", "San Diego", "San Francisco", "San Jose", "Oakland", "Sacramento"],
    "NV": ["Las Vegas", "Reno", "Henderson"],
    "WA": ["Seattle", "Tacoma", "Spokane", "Bellevue"],
    "OR": ["Portland", "Eugene", "Salem"],
    "ID": ["Boise", "Idaho Falls", "Coeur d'Alene"],
    "OH": ["Columbus", "Cleveland", "Cincinnati", "Dayton"],
    "KY": ["Louisville", "Lexington", "Bowling Green"],
    "WV": ["Charleston", "Morgantown", "Huntington"],
}

# planID, name, meals_per_month, monthly_fee, share of new customers
PLANS = [
    ("P01", "Solo Plan", 8, "79.99", 0.35),
    ("P02", "Couple Plan", 12, "109.99", 0.30),
    ("P03", "Family Plan", 20, "169.99", 0.25),
    ("P04", "Family Plus Plan", 30, "239.99", 0.10),
]

# restrictionID, name, share of users who follow it
RESTRICTIONS = [
    ("DR01", "Vegetarian", 0.08),
    ("DR02", "Vegan", 0.03),
    ("DR03", "Pescatarian", 0.04),
    ("DR04", "Gluten-Free", 0.08),
    ("DR05", "Dairy-Free", 0.07),
    ("DR06", "Nut-Free", 0.04),
    ("DR07", "Shellfish-Free", 0.04),
    ("DR08", "Egg-Free", 0.02),
]
# A user follows at most one of these (vegan already implies vegetarian).
DIET_STYLES = {"DR01", "DR02", "DR03"}

# ---------------------------------------------------------------------------
# Excludes: keyword rules on food item names (USDA names look like
# "Chicken, broilers or fryers, breast, raw" or "Cheese, cheddar").
# A food is excluded when it matches a keyword and none of the exceptions.
# ---------------------------------------------------------------------------

FOOD_GROUPS = {
    "meat": (
        r"beef|pork|chicken|turkey|lamb|veal|bacon|ham|hams|sausages?|venison|duck|goose|bison|"
        r"salami|pepperoni|bologna|frankfurters?|hot dogs?|meat|meats|broilers|poultry|lard|"
        r"pastrami|liver|rabbit|goat|quail|pheasant|elk|gelatin|chorizo|prosciutto|meatballs?|"
        r"jerky|bratwurst|kielbasa|animal fat|game|ostrich|emu|buffalo|boar|deer|moose|caribou|squab|"
        r"frog legs",
        r"meatless|vegetarian|imitation|vegan|plant-based|meat substitute|veggie",
    ),
    "fish": (
        r"fish|salmon|tuna|cod|tilapia|anchov(y|ies)|sardines?|trout|halibut|catfish|mackerel|"
        r"haddock|pollock|herring|flounder|snapper|bass|swordfish|roe|caviar|mahimahi|perch|"
        r"pike|whitefish|sole|grouper",
        r"imitation",
    ),
    "shellfish": (
        r"shrimp|crabs?|lobsters?|clams?|oysters?|mussels?|scallops?|crayfish|crustaceans|"
        r"mollusks|squid|octopus|calamari|prawns?",
        r"squash|ostrich|imitation",
    ),
    "dairy": (
        r"milk|cheese|cheeses|butter|cream|yogurt|whey|casein|ghee|buttermilk|kefir|"
        r"ice creams?|half and half|custard",
        r"peanut butter|almond butter|cashew butter|nut butter|sesame butter|seed butter|"
        r"apple butter|cocoa butter|coconut milk|coconut cream|soymilk|soy milk|almond milk|"
        r"rice milk|oat milk|cream of tartar|non-?dairy|imitation|dairy-free|vegan",
    ),
    "egg": (
        r"eggs?|mayonnaise|meringue",
        r"egg substitute|eggless|imitation|vegan",
    ),
    "gluten": (
        r"wheat|flour|barley|rye|breads?|pasta|spaghetti|macaroni|noodles|couscous|bulgur|"
        r"semolina|seitan|crackers?|croutons|tortillas?|biscuits?|beer|malt|cakes?|cookies|"
        r"pie crust|pretzels?|waffles?|pancakes?|muffins?|bagels?|rolls|farina|spelt|"
        r"triticale|durum|bread crumbs|stuffing|dumplings?|pizza",
        r"rice flour|corn flour|almond flour|potato flour|soy flour|coconut flour|"
        r"chickpea flour|tapioca|rice noodles|corn tortillas?|tortillas?, ready-to-bake or -fry, corn|"
        r"gluten-free|rice cakes?|cornbread",
    ),
    "nuts": (
        r"nuts?|almonds?|walnuts?|pecans?|cashews?|pistachios?|hazelnuts?|filberts|macadamia|"
        r"brazilnuts|pine nuts|peanuts?|praline|marzipan|nutella",
        r"water chestnuts?|nutmeg|butternut|coconut|doughnuts?|nut-free",
    ),
    "honey": (r"honey", r"honeydew"),
}

RESTRICTION_GROUPS = {
    "DR01": ["meat", "fish", "shellfish"],                            # Vegetarian
    "DR02": ["meat", "fish", "shellfish", "dairy", "egg", "honey"],   # Vegan
    "DR03": ["meat"],                                                 # Pescatarian
    "DR04": ["gluten"],                                               # Gluten-Free
    "DR05": ["dairy"],                                                # Dairy-Free
    "DR06": ["nuts"],                                                 # Nut-Free
    "DR07": ["shellfish"],                                            # Shellfish-Free
    "DR08": ["egg"],                                                  # Egg-Free
}


def compile_groups():
    compiled = {}
    for group, (words, exceptions) in FOOD_GROUPS.items():
        compiled[group] = (
            re.compile(rf"\b({words})\b", re.IGNORECASE),
            re.compile(rf"\b({exceptions})\b", re.IGNORECASE),
        )
    return compiled


def food_groups_of(name, compiled):
    """Return the set of food groups a food item belongs to, from its name."""
    groups = set()
    for group, (words, exceptions) in compiled.items():
        if words.search(name) and not exceptions.search(name):
            groups.add(group)
    return groups


# ---------------------------------------------------------------------------
# Reading the real data (Recipe, Food_Item, Contains)
# ---------------------------------------------------------------------------

def open_csv(path):
    csv.field_size_limit(sys.maxsize)
    f = open(path, newline="", encoding="utf-8-sig")
    reader = csv.reader(f)
    header = [h.strip().lower() for h in next(reader)]
    return f, reader, header


def find_column(header, candidates, path):
    for c in candidates:
        if c in header:
            return header.index(c)
    sys.exit(f"{path}: no column named any of {candidates}. Columns are {header}.")


def read_real_data(recipe_path, food_path, contains_path, menu_path=None, excludes_path=None):
    """Return (recipes, foods, contains, excludes), or None if any of the three files is missing.

    recipes are the recipes that may go on the menu: those in menu.csv when it exists, else all.
    contains is kept only for those recipes (the full data has ~17M rows). excludes is a list of
    (restrictionID, itemID) from excludes.csv, or None to use the keyword rules."""
    missing = [p for p in (recipe_path, food_path, contains_path) if not p.exists()]
    if missing:
        for p in missing:
            print(f"  missing {p}")
        return None

    f, reader, header = open_csv(recipe_path)
    rid = find_column(header, ["recipeid", "recipe_id", "id"], recipe_path)
    recipes = [row[rid] for row in reader if row]
    f.close()
    if menu_path and menu_path.exists():
        all_recipes = set(recipes)
        f, reader, header = open_csv(menu_path)
        mid = find_column(header, ["recipeid", "recipe_id", "id"], menu_path)
        recipes = [row[mid] for row in reader if row]
        f.close()
        unknown = [r for r in recipes if r not in all_recipes]
        if unknown:
            sys.exit(f"{menu_path}: {len(unknown)} recipeIDs are not in {recipe_path}, e.g. {unknown[:3]}")
        print(f"  menu: {len(recipes):,} of {len(all_recipes):,} recipes ({menu_path.name})")
        del all_recipes
    on_menu = set(recipes)

    f, reader, header = open_csv(food_path)
    iid = find_column(header, ["itemid", "item_id", "id"], food_path)
    nid = find_column(header, ["name", "description"], food_path)
    foods = {row[iid]: row[nid] for row in reader if row}
    f.close()

    f, reader, header = open_csv(contains_path)
    crid = find_column(header, ["recipeid", "recipe_id"], contains_path)
    ciid = find_column(header, ["itemid", "item_id"], contains_path)
    contains = defaultdict(set)
    for row in reader:
        if row and row[crid] in on_menu:
            contains[row[crid]].add(row[ciid])
    f.close()

    excludes = None
    if excludes_path and excludes_path.exists():
        f, reader, header = open_csv(excludes_path)
        xr = find_column(header, ["restrictionid", "restriction_id"], excludes_path)
        xi = find_column(header, ["itemid", "item_id"], excludes_path)
        excludes = [(row[xr], row[xi]) for row in reader if row]
        f.close()
        known = {r[0] for r in RESTRICTIONS}
        bad = [x for x in excludes if x[0] not in known or x[1] not in foods]
        if bad:
            sys.exit(f"{excludes_path}: {len(bad)} rows name an unknown restriction or food, e.g. {bad[:3]}")
        print(f"  excludes: {len(excludes):,} rows ({excludes_path.name})")

    if not recipes or not foods:
        sys.exit("The real Recipe or Food_Item file has no rows.")
    return recipes, foods, contains, excludes


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------

def next_month(d):
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def month_starts(first, last):
    """First day of every month from first's month through last's month."""
    m = first.replace(day=1)
    while m <= last:
        yield m
        m = next_month(m)


def random_date(rng, a, b):
    return a + timedelta(days=rng.randint(0, (b - a).days))


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

class Generator:
    def __init__(self, args, recipes, foods, contains, excludes=None):
        self.seed = args.seed
        self.fake = Faker("en_US")
        self.today = args.today
        self.start = args.start
        self.n_users = args.users
        self.unpacked_days = args.unpacked_days
        self.availability = args.availability
        self.recipes = recipes
        self.foods = foods
        self.contains = contains
        self.real_excludes = excludes
        self.plans = {p[0]: p for p in PLANS}
        self.has_real = recipes is not None
        self.users_without_menu = 0

    def stream(self, step):
        """Give each step its own random stream, so the tables that don't need the
        real data come out the same whether or not the real data is there."""
        self.rng = random.Random(f"{self.seed}:{step}")
        self.fake.seed_instance(f"{self.seed}:{step}")

    # -- simple tables ------------------------------------------------------

    def make_centers(self):
        self.center_rows = [(cid, name, state) for cid, name, state, _ in CENTERS]
        self.center_for_state = {s: cid for cid, _, _, states in CENTERS for s in states}

    def make_employees(self):
        self.stream("employees")
        self.employee_rows = []
        self.employees_at = defaultdict(list)
        n = 0
        for cid, *_ in CENTERS:
            for _ in range(self.rng.randint(14, 24)):
                n += 1
                eid = f"E{n:04d}"
                self.employee_rows.append((eid, self.fake.name(), cid))
                self.employees_at[cid].append(eid)

    def make_plans(self):
        self.plan_rows = [(pid, name, fee, meals) for pid, name, meals, fee, _ in PLANS]

    def make_restrictions(self):
        self.restriction_rows = [(rid, name) for rid, name, _ in RESTRICTIONS]

    def make_excludes(self):
        if self.real_excludes is not None:          # excludes.csv from the real-data pipeline
            self.exclude_rows = sorted(set(self.real_excludes))
            self.excluded = {rid: set() for rid, _, _ in RESTRICTIONS}
            for rid, iid in self.exclude_rows:
                self.excluded[rid].add(iid)
            return
        compiled = compile_groups()
        groups_of_item = {iid: food_groups_of(name, compiled) for iid, name in self.foods.items()}
        self.excluded = {}
        self.exclude_rows = []
        for rid, _, _ in RESTRICTIONS:
            bad = set(RESTRICTION_GROUPS[rid])
            items = sorted(iid for iid, g in groups_of_item.items() if g & bad)
            self.excluded[rid] = set(items)
            self.exclude_rows += [(rid, iid) for iid in items]

    def make_available(self):
        """Each recipe is on the menu at a random ~70% of centers (at least one)."""
        self.stream("available")
        self.available_at = defaultdict(list)
        self.available_rows = []
        center_ids = [c[0] for c in CENTERS]
        for r in self.recipes:
            centers = [c for c in center_ids if self.rng.random() < self.availability]
            if not centers:
                centers = [self.rng.choice(center_ids)]
            for c in centers:
                self.available_at[c].append(r)
                self.available_rows.append((r, c))

    # -- users and their restrictions --------------------------------------

    def make_users(self):
        self.stream("users")
        states = list(STATE_WEIGHTS)
        cum = []
        total = 0
        for s in states:
            total += STATE_WEIGHTS[s]
            cum.append(total)

        self.user_rows = []
        self.user_center = {}
        self.user_restrictions = {}
        self.user_restriction_rows = []
        used_emails = set()

        for n in range(1, self.n_users + 1):
            uid = f"U{n:05d}"
            state = states[bisect(cum, self.rng.random() * total)]
            first, last = self.fake.first_name(), self.fake.last_name()
            email = None
            while email is None or email in used_emails:
                domain = self.rng.choice(["gmail.com", "yahoo.com", "outlook.com", "icloud.com",
                                          "hotmail.com", "uchicago.edu"])
                sep = self.rng.choice([".", "_", ""])
                email = f"{first.lower()}{sep}{last.lower()}{self.rng.randint(1, 999)}@{domain}"
                email = re.sub(r"[^a-z0-9._@]", "", email)
            used_emails.add(email)
            center = self.center_for_state[state]
            self.user_rows.append((
                uid, f"{first} {last}", email, self.fake.street_address(),
                self.rng.choice(CITIES[state]), state,
                self.fake.zipcode_in_state(state_abbr=state), center,
            ))
            self.user_center[uid] = center

            chosen = []
            for rid, _, share in RESTRICTIONS:
                if self.rng.random() < share:
                    if rid in DIET_STYLES and any(c in DIET_STYLES for c in chosen):
                        continue
                    chosen.append(rid)
            self.user_restrictions[uid] = frozenset(chosen)
            self.user_restriction_rows += [(uid, rid) for rid in chosen]

    # -- which recipes each user can order ---------------------------------

    def build_menus(self):
        """Allowed recipes per (center, restriction set), with popularity weights."""
        self.stream("menus")
        order = list(self.recipes)
        self.rng.shuffle(order)
        # A few recipes are hits, most are ordered now and then.
        self.popularity = {r: 1.0 / (rank + 8) ** 0.9 for rank, r in enumerate(order)}

        self.menus = {}
        for uid, center in self.user_center.items():
            key = (center, self.user_restrictions[uid])
            if key in self.menus:
                continue
            banned = set()
            for rid in key[1]:
                banned |= self.excluded[rid]
            allowed = [r for r in self.available_at[center] if not (self.contains.get(r, set()) & banned)]
            cum, total = array("d"), 0.0     # an array, not a list: menus can hold ~400K recipes each
            for r in allowed:
                total += self.popularity[r]
                cum.append(total)
            self.menus[key] = (allowed, cum, total)

    # -- subscriptions, payments, orders -----------------------------------

    def make_subscriptions(self):
        """Each user has one plan at a time; switching plans ends the old subscription."""
        self.stream("subscriptions")
        months = list(month_starts(self.start, self.today - timedelta(days=7)))
        month_weights = [1 + 0.08 * i for i in range(len(months))]   # the business is growing
        plan_ids = [p[0] for p in PLANS]
        plan_shares = [p[4] for p in PLANS]

        self.subs = []   # [user, plan, start, end or None, status]
        for uid, *_ in self.user_rows:
            m = self.rng.choices(months, month_weights)[0]
            start = random_date(self.rng, m, min(next_month(m) - timedelta(days=1), self.today - timedelta(days=7)))
            plan = self.rng.choices(plan_ids, plan_shares)[0]
            while True:
                end = start + timedelta(days=self.rng.randint(45, 420))
                if end >= self.today:
                    self.subs.append([uid, plan, start, None, "active"])
                    break
                event = self.rng.choices(["switch", "cancel", "pause"], [0.55, 0.28, 0.17])[0]
                if event == "switch":
                    self.subs.append([uid, plan, start, end, "cancelled"])
                    plan = self.rng.choice([p for p in plan_ids if p != plan])
                    start = end + timedelta(days=1)
                    continue
                # A paused subscription keeps its row; end_date is the day it was paused.
                self.subs.append([uid, plan, start, end, "cancelled" if event == "cancel" else "paused"])
                break

        self.subs.sort(key=lambda s: (s[2], s[0]))
        self.subscription_rows = []
        for n, s in enumerate(self.subs, 1):
            s.insert(0, f"S{n:06d}")          # [sid, user, plan, start, end, status]
            self.subscription_rows.append((s[0], s[3], s[4], s[5], s[1], s[2]))

    def make_payments(self):
        """First payment on the start date, then one on (or just after) the 1st of each month.

        About 7% of active subscribers haven't paid for the current month yet.
        """
        self.stream("payments")
        current_month = self.today.replace(day=1)
        payments = []
        for sid, uid, plan, start, end, status in self.subs:
            fee = self.plans[plan][3]
            last = min(end or self.today, self.today)
            payments.append((start, fee, sid))
            m = next_month(start)
            while m <= last:
                if m == current_month and status == "active" and self.rng.random() < 0.07:
                    break
                # Past months: a few bills go through a day or a few late.
                late = 0 if m == current_month else self.rng.choice([0] * 8 + [1, 2, 3, 4])
                billed = m + timedelta(days=late)
                if billed <= self.today and (end is None or billed <= end):
                    payments.append((billed, fee, sid))
                m = next_month(m)
        payments.sort()
        self.payment_rows = [(f"PM{n:07d}", fee, d, sid) for n, (d, fee, sid) in enumerate(payments, 1)]

    def pick_favorites(self, allowed, cum, total, k):
        favs = set()
        for _ in range(k * 4):
            if len(favs) >= k or len(favs) >= len(allowed):
                break
            favs.add(allowed[bisect(cum, self.rng.random() * total)])
        return sorted(favs)   # sorted, not set order, so every run gives the same data

    def make_orders(self):
        """Each month a user orders up to their plan's meal limit, from recipes that are
        available at their center and fit their dietary restrictions."""
        self.stream("orders")
        rng = self.rng
        orders = []
        user_taste = {}
        for sid, uid, plan, start, end, status in self.subs:
            center = self.user_center[uid]
            allowed, cum, total = self.menus[(center, self.user_restrictions[uid])]
            if not allowed:
                self.users_without_menu += 1
                continue
            if uid not in user_taste:
                usage = 1.0 if rng.random() < 0.15 else rng.uniform(0.55, 1.0)
                user_taste[uid] = (usage, self.pick_favorites(allowed, cum, total, rng.randint(6, 15)))
            usage, favorites = user_taste[uid]
            quota = self.plans[plan][2]
            last = min(end or self.today, self.today)
            staff = self.employees_at[center]

            for m in month_starts(start, last):
                period_start = max(m, start)
                period_end = min(next_month(m) - timedelta(days=1), last)
                month_days = (next_month(m) - m).days
                expected = quota * usage * ((period_end - period_start).days + 1) / month_days
                n = int(expected) + (rng.random() < expected - int(expected))
                for _ in range(min(n, quota)):
                    ordered = random_date(rng, period_start, period_end)
                    if favorites and rng.random() < 0.55:
                        recipe = rng.choice(favorites)
                    else:
                        recipe = allowed[bisect(cum, rng.random() * total)]
                    delivered = ordered + timedelta(days=rng.randint(2, 5))
                    packed_by = "" if (self.today - ordered).days < self.unpacked_days else rng.choice(staff)
                    orders.append((ordered, delivered, uid, recipe, packed_by))

        orders.sort(key=lambda o: (o[0], o[2]))
        self.order_rows = [(f"O{n:012d}", *o) for n, o in enumerate(orders, 1)]

    def run(self):
        self.make_centers()
        self.make_employees()
        self.make_plans()
        self.make_restrictions()
        self.make_users()
        self.make_subscriptions()
        self.make_payments()
        if self.has_real:        # these three point at the real Recipe / Food_Item data
            self.make_excludes()
            self.make_available()
            self.build_menus()
            self.make_orders()

    # -- checks -----------------------------------------------------------

    def check(self):
        """Sanity checks on the generated data. Raises AssertionError on a problem."""
        users = {u[0] for u in self.user_rows}
        emps = {e[0]: e[2] for e in self.employee_rows}
        subs_by_user = defaultdict(list)
        for sid, uid, plan, start, end, status in self.subs:
            assert uid in users and plan in self.plans
            assert end is None or end >= start
            subs_by_user[uid].append((start, end or date.max, plan, status))
        for uid, subs in subs_by_user.items():
            subs.sort()
            for a, b in zip(subs, subs[1:]):
                assert a[1] < b[0], f"{uid} has overlapping subscriptions"
            assert sum(s[3] == "active" for s in subs) <= 1

        sub_ids = {s[0] for s in self.subs}
        for pid, amount, billed, sid in self.payment_rows:
            assert sid in sub_ids and billed <= self.today and float(amount) > 0

        if not self.has_real:
            return
        per_month = Counter()
        on_menu_at = {c: set(rs) for c, rs in self.available_at.items()}
        banned = {}
        for oid, ordered, delivered, uid, recipe, emp in self.order_rows:
            center = self.user_center[uid]
            assert delivered > ordered and ordered <= self.today
            assert emp == "" or emps[emp] == center, "packed at the wrong center"
            restr = self.user_restrictions[uid]
            if restr not in banned:
                banned[restr] = set().union(*(self.excluded[r] for r in restr))
            assert recipe in on_menu_at[center], "recipe not available at the user's center"
            assert not (self.contains.get(recipe, set()) & banned[restr]), "recipe breaks a restriction"
            per_month[(uid, ordered.replace(day=1))] += 1
        biggest = max(p[2] for p in PLANS)
        assert all(v <= biggest for v in per_month.values())


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

TABLES = [
    ("distribution_center", ["centerID", "name", "state"], "center_rows"),
    ("employee", ["employeeID", "name", "centerID"], "employee_rows"),
    ("plan", ["planID", "name", "monthly_fee", "meals_per_month"], "plan_rows"),
    ("users", ["userID", "name", "email", "street", "city", "state", "zip", "centerID"], "user_rows"),
    ("dietary_restriction", ["restrictionID", "name"], "restriction_rows"),
    ("user_restriction", ["userID", "restrictionID"], "user_restriction_rows"),
    ("excludes", ["restrictionID", "itemID"], "exclude_rows"),           # needs real data
    ("available", ["recipeID", "centerID"], "available_rows"),           # needs real data
    ("subscription", ["subscriptionID", "start_date", "end_date", "status", "userID", "planID"],
     "subscription_rows"),
    ("payment", ["paymentID", "amount", "billing_date", "subscriptionID"], "payment_rows"),
    ("orders", ["orderID", "date_ordered", "delivery_date", "userID", "recipeID", "employeeID"],
     "order_rows"),                                                       # needs real data
]
NEEDS_REAL = {"excludes", "available", "orders"}


def write_tables(gen, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, columns, attr in TABLES:
        path = out_dir / f"{name}.csv"
        if name in NEEDS_REAL and not gen.has_real:
            # Remove output from an earlier run so it can't be loaded by mistake.
            stale = " (removed the old file)" if path.exists() else ""
            path.unlink(missing_ok=True)
            print(f"  {name + '.csv':26}   skipped: needs the real data{stale}")
            continue
        rows = getattr(gen, attr)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(columns)
            for row in rows:
                w.writerow("" if v is None else v.isoformat() if isinstance(v, date) else v for v in row)
        print(f"  {name + '.csv':26} {len(rows):>9,} rows")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    final = ROOT / "data" / "final"
    real = final if (final / "recipe.csv").exists() else ROOT / "data" / "real"
    p.add_argument("--recipes", type=Path, default=real / "recipe.csv", help="real Recipe CSV")
    p.add_argument("--food-items", type=Path, default=real / "food_item.csv", help="real Food_Item CSV")
    p.add_argument("--contains", type=Path, default=real / "contains.csv", help="real Contains CSV")
    p.add_argument("--menu", type=Path, default=real / "menu.csv",
                   help="recipeIDs allowed on the menu (optional; default: every recipe)")
    p.add_argument("--excludes", type=Path, default=real / "excludes.csv",
                   help="Excludes rows to use (optional; default: keyword rules on food names)")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "generated", help="output folder")
    p.add_argument("--users", type=int, default=6000, help="number of users (default 6000)")
    p.add_argument("--today", type=date.fromisoformat, default=date(2026, 12, 3),
                   help="the 'current' date the data ends on (default 2026-12-03)")
    p.add_argument("--start", type=date.fromisoformat, default=date(2024, 12, 1),
                   help="when the first customers joined (default 2024-12-01)")
    p.add_argument("--availability", type=float, default=0.7,
                   help="chance a recipe is on a given center's menu (default 0.7)")
    p.add_argument("--unpacked-days", type=int, default=2,
                   help="orders newer than this many days have no employee yet (default 2; 0 = all packed)")
    p.add_argument("--seed", type=int, default=53001, help="random seed (default 53001)")
    args = p.parse_args()

    print(f"Reading real data from {args.recipes.parent}...")
    real_data = read_real_data(args.recipes, args.food_items, args.contains, args.menu, args.excludes)
    if real_data:
        recipes, foods, contains, excludes = real_data
        print(f"  {len(recipes):,} menu recipes, {len(foods):,} food items, "
              f"{sum(len(v) for v in contains.values()):,} contains rows for the menu recipes")
        if (args.recipes.parent / "STAND-IN.txt").exists():
            print("  NOTE: these are the STAND-IN real data files, not the final ones.\n"
                  "  See data/real/STAND-IN.txt for how to swap in the real files.")
    else:
        recipes = foods = contains = excludes = None
        print("  Real Recipe / Food_Item / Contains not found, so Orders, Available and\n"
              "  Excludes will be skipped. Put the real CSVs in data/real/ (or pass\n"
              "  --recipes / --food-items / --contains) and run this again to add them.")

    print("Generating...")
    gen = Generator(args, recipes, foods, contains, excludes)
    gen.run()
    gen.check()
    if gen.users_without_menu:
        print(f"  note: {gen.users_without_menu} subscriptions had no recipe that fits "
              "their center and restrictions, so they have no orders")

    print(f"Writing to {args.out}:")
    write_tables(gen, args.out)


if __name__ == "__main__":
    main()
