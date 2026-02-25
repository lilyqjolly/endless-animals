import os
import uuid
import random
import threading
import time
import re
from typing import Optional
import requests as req
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)

# ---------------------------------------------------------------------------
# In-memory state (per-process, reset on restart)
# ---------------------------------------------------------------------------
animals_seen: dict = {}        # id → {url, source, label, votes}
used_urls: set = set()         # prevent repeats
image_cache: list = []         # pre-fetched images ready to serve
vote_history: list = []        # ordered list of {winner_id, loser_id}
cache_lock = threading.Lock()

# Track API health: source_name → consecutive failure count
api_failures: dict = {}
api_disabled_until: dict = {}  # source_name → timestamp when re-enabled

API_TIMEOUT = 5
FAILURE_THRESHOLD = 3
DISABLE_DURATION = 60  # seconds
CACHE_LOW = 10
CACHE_TARGET = 20

# ---------------------------------------------------------------------------
# Breed name helpers
# ---------------------------------------------------------------------------

def _titleize(s: str) -> str:
    """Convert slug like 'golden-retriever' to 'Golden Retriever'."""
    return s.replace("-", " ").replace("_", " ").title()


def _dog_breed_from_url(url: str) -> str:
    """Extract breed name from Dog CEO URL."""
    m = re.search(r'/breeds/([^/]+)/', url)
    if m:
        parts = m.group(1).split("-")
        if len(parts) == 2:
            return _titleize(parts[1]) + " " + _titleize(parts[0])
        return _titleize(parts[0])
    return "Dog"


# ---------------------------------------------------------------------------
# Huge animal species list for Wikipedia/Wikimedia fetching
# ---------------------------------------------------------------------------

ANIMAL_SPECIES = [
    # Dogs (trimmed to a handful)
    "Golden Retriever", "Siberian Husky", "Corgi", "Pomeranian (dog)",
    "Samoyed (dog)", "Bernese Mountain Dog", "Shiba Inu",

    # Cats (trimmed to a handful)
    "Maine Coon", "Ragdoll", "Bengal cat", "Scottish Fold", "Sphynx cat",

    # Wild cats
    "Lion", "Tiger", "Cheetah", "Leopard", "Snow leopard", "Jaguar",
    "Cougar", "Lynx", "Caracal", "Ocelot", "Serval", "Clouded leopard",
    "Sand cat", "Fishing cat", "Pallas's cat", "Black-footed cat",
    "Margay", "Jaguarundi",

    # Bears
    "Polar bear", "Grizzly bear", "Giant panda", "Red panda",
    "Sun bear", "Spectacled bear", "Sloth bear", "American black bear",

    # Primates
    "Chimpanzee", "Gorilla", "Orangutan", "Ring-tailed lemur",
    "Golden lion tamarin", "Mandrill", "Baboon", "Capuchin monkey",
    "Proboscis monkey", "Red howler monkey", "Spider monkey",
    "Pygmy marmoset", "Tarsier", "Aye-aye", "Sifaka", "Gibbon",
    "Red ruffed lemur", "Emperor tamarin", "Bonobo",

    # Elephants & large mammals
    "African elephant", "Asian elephant", "Hippopotamus",
    "Rhinoceros", "Giraffe", "Zebra", "Okapi", "Wildebeest",
    "African buffalo", "Bongo (antelope)",

    # Deer & antelope
    "White-tailed deer", "Elk", "Moose", "Reindeer",
    "Impala", "Gazelle", "Kudu", "Springbok",
    "Muntjac", "Pronghorn", "Markhor",

    # Marine mammals
    "Bottlenose dolphin", "Orca", "Humpback whale", "Sea otter",
    "Harbor seal", "Walrus", "Manatee", "Narwhal", "Beluga whale",
    "Elephant seal", "Dugong", "Sea lion", "Spinner dolphin",
    "Blue whale", "Sperm whale",

    # Rodents & small mammals
    "Hamster", "Guinea pig", "Chinchilla", "Capybara",
    "Red squirrel", "Chipmunk", "Prairie dog", "Porcupine",
    "Beaver", "Harvest mouse", "Dormouse", "Naked mole-rat",
    "Flying squirrel", "Groundhog", "Gerbil", "Degu",
    "Jerboa", "Patagonian mara", "Viscacha",

    # Rabbits & small mammals
    "European rabbit", "Hedgehog", "Ferret", "Sugar glider",
    "Meerkat", "Raccoon", "Red panda", "Skunk",
    "Badger", "Pine marten", "Stoat", "Weasel",
    "River otter", "Sea otter",

    # Foxes & wolves & canines
    "Red fox", "Arctic fox", "Fennec fox", "Gray wolf",
    "Coyote", "African wild dog", "Maned wolf", "Bat-eared fox",
    "Dhole", "Raccoon dog",

    # Marsupials & Australian animals
    "Koala", "Kangaroo", "Wombat", "Platypus",
    "Quokka", "Echidna", "Tasmanian devil",
    "Numbat", "Bilby", "Quoll", "Wallaby",
    "Tree-kangaroo", "Possum", "Bandicoot",

    # Bats
    "Flying fox", "Honduran white bat", "Fruit bat",
    "Long-eared bat",

    # Birds — raptors
    "Bald eagle", "Golden eagle", "Peregrine falcon", "Barn owl",
    "Snowy owl", "Great horned owl", "Secretary bird", "Harpy eagle",
    "Osprey", "Red-tailed hawk",

    # Birds — tropical & colorful
    "Scarlet macaw", "Blue-and-yellow macaw", "Cockatiel",
    "Budgerigar", "Peacock", "Flamingo", "Kingfisher",
    "Toucan", "Bee-eater", "Lilac-breasted roller",
    "Resplendent quetzal", "Gouldian finch", "Mandarin duck",
    "Victoria crowned pigeon", "Rainbow lorikeet",
    "Hyacinth macaw", "Sun conure", "Eclectus parrot",

    # Birds — others
    "Hummingbird", "Robin (bird)", "Blue jay", "Cardinal (bird)",
    "Penguin", "Emperor penguin", "Pelican", "Crane (bird)",
    "Swan", "Kookaburra", "Puffin", "Shoebill",
    "Kakapo", "Kiwi (bird)", "Cassowary", "Emu",
    "Ostrich", "Albatross", "Frigatebird",

    # Reptiles
    "Chameleon", "Gecko", "Bearded dragon", "Green iguana",
    "Komodo dragon", "Red-eared slider", "Box turtle",
    "Green sea turtle", "Saltwater crocodile", "Nile crocodile",
    "King cobra", "Ball python", "Corn snake",
    "Blue-tongued skink", "Frilled-neck lizard", "Thorny devil",
    "Galápagos tortoise", "Leatherback sea turtle", "Gharial",
    "Gila monster", "Tuatara", "Marine iguana",

    # Amphibians
    "Red-eyed tree frog", "Poison dart frog", "Axolotl",
    "Fire salamander", "Bullfrog", "Glass frog",
    "Tomato frog", "Chinese giant salamander", "Newt",

    # Insects
    "Monarch butterfly", "Blue morpho butterfly", "Ladybug",
    "Praying mantis", "Dragonfly", "Honeybee", "Bumblebee",
    "Atlas moth", "Luna moth", "Jewel beetle", "Stag beetle",
    "Ant", "Firefly", "Walking stick insect", "Orchid mantis",
    "Dung beetle", "Rhinoceros beetle", "Hercules beetle",
    "Leaf insect", "Cicada", "Damselfly",
    "Hoverfly", "Robber fly", "Katydid",

    # Arachnids
    "Jumping spider", "Peacock spider", "Tarantula",
    "Orb-weaver spider", "Scorpion",

    # Ocean creatures
    "Clownfish", "Blue tang", "Seahorse", "Jellyfish",
    "Octopus", "Manta ray", "Whale shark", "Starfish",
    "Hermit crab", "Sea anemone", "Cuttlefish",
    "Nautilus", "Lionfish", "Moorish idol", "Mandarin fish",
    "Sea slug", "Nudibranch", "Giant Pacific octopus",
    "Leafy seadragon", "Pufferfish", "Anglerfish",
    "Chambered nautilus", "Blue-ringed octopus",
    "Crown-of-thorns starfish", "Christmas tree worm",
    "Mantis shrimp", "Japanese spider crab",

    # Arctic & tundra
    "Arctic hare", "Pika", "Musk ox",
    "Snowy owl", "Ptarmigan", "Lemming",
    "Arctic tern", "Harp seal",

    # Savannah & Africa
    "Warthog", "Hyena", "Aardvark",
    "Pangolin", "Honey badger", "African civet",
    "Gerenuk", "Dik-dik", "Serval",
    "Aardwolf", "Bushbaby", "Genet (animal)",

    # Jungle & tropical
    "Sloth", "Anteater", "Tapir",
    "Tree frog", "Tamarin", "Kinkajou",
    "Binturong", "Coatimundi", "Ocelot",
    "Okapi", "Clouded leopard", "Sun bear",
    "Harpy eagle", "Basilisk lizard", "Toucan",
    "Howler monkey", "Poison dart frog",
    "Glass frog", "Caiman",

    # Farm animals
    "Alpaca", "Llama", "Pygmy goat", "Miniature horse",
    "Highland cattle", "Sheep", "Donkey",
    "Pig", "Rooster", "Duck", "Goose",
    "Angora rabbit", "Silkie chicken",

    # Unusual / cute / weird
    "Quokka", "Slow loris", "Pika", "Kinkajou",
    "Margay", "Binturong", "Coatimundi",
    "Naked mole-rat", "Star-nosed mole", "Aye-aye",
    "Blobfish", "Fossa (animal)", "Tenrec",
    "Okapi", "Saiga antelope", "Proboscis monkey",
    "Babirusa", "Dugong", "Pangolin",
    "Tarsier", "Kakapo", "Shoebill",
    "Axolotl", "Capybara", "Quokka",
    "Tapir", "Manatee", "Narwhal",
    "Blob sculpin", "Dumbo octopus",
    "Pink fairy armadillo", "Chinese water deer",
    "Chevrotain", "Gerenuk",
    "Long-eared jerboa", "Sunda colugo",
    "Markhor", "Bharal", "Ibex",
    "Cassowary", "Hoatzin", "Potoo",
    "Secretary bird", "Shoebill",
    "Superb bird-of-paradise", "Magnificent frigatebird",
    "Blue-footed booby", "Red-lipped batfish",
    "Mimic octopus", "Blanket octopus",

    # Baby animals (Wikipedia has dedicated articles)
    "Joey (marsupial)", "Foal", "Calf", "Lamb",
    "Piglet", "Duckling", "Gosling", "Chick",
    "Puppy", "Kitten", "Cub",
]

# Remove duplicates
ANIMAL_SPECIES = list(dict.fromkeys(ANIMAL_SPECIES))

# Track which species have been used to maximize variety
used_species: set = set()


def _get_fresh_species() -> str:
    """Pick a species that hasn't been used yet. Reset if exhausted."""
    global used_species
    available = [s for s in ANIMAL_SPECIES if s not in used_species]
    if not available:
        used_species = set()
        available = ANIMAL_SPECIES[:]
    choice = random.choice(available)
    used_species.add(choice)
    return choice


# Cat breed IDs for The Cat API
CAT_BREED_IDS = [
    "abys", "aege", "abob", "acur", "asho", "awir", "amau", "amis",
    "bali", "bamb", "beng", "birm", "bomb", "bslo", "bsho", "bure",
    "buri", "cspa", "ctif", "char", "chau", "chee", "csho", "crex",
    "cymr", "cypr", "drex", "dons", "lihu", "emau", "ebur", "esho",
    "hbro", "hima", "jbob", "java", "khao", "kora", "kurl", "lape",
    "mcoo", "mala", "manx", "munc", "nebe", "norw", "ocic", "orie",
    "pers", "pixi", "raga", "ragd", "rblu", "sava", "sfol", "srex",
    "siam", "sibe", "sing", "snow", "soma", "sphy", "tonk", "toyg",
    "tang", "tvan", "ycho",
]

# ---------------------------------------------------------------------------
# Animal API fetchers
# ---------------------------------------------------------------------------

def _source_available(source: str) -> bool:
    until = api_disabled_until.get(source, 0)
    if time.time() < until:
        return False
    if until and time.time() >= until:
        api_disabled_until.pop(source, None)
        api_failures[source] = 0
    return True


def _record_failure(source: str):
    api_failures[source] = api_failures.get(source, 0) + 1
    if api_failures[source] >= FAILURE_THRESHOLD:
        api_disabled_until[source] = time.time() + DISABLE_DURATION


def _record_success(source: str):
    api_failures[source] = 0


def fetch_wikipedia_animal() -> Optional[dict]:
    """Fetch a random animal image from Wikipedia/Wikimedia Commons.
    Uses the Wikipedia API to get the main image for an animal article.
    """
    source = "wikipedia"
    if not _source_available(source):
        return None

    species = _get_fresh_species()
    # Clean label for display (remove disambiguation like "(dog)")
    label = re.sub(r'\s*\([^)]*\)', '', species)

    try:
        # Use Wikipedia API to get page images
        r = req.get(
            "https://en.wikipedia.org/api/rest_v1/page/summary/" + species.replace(" ", "_"),
            timeout=API_TIMEOUT,
            headers={"User-Agent": "EndlessAnimals/1.0 (cute animal game)"},
        )
        r.raise_for_status()
        data = r.json()

        # Get the thumbnail or original image
        url = ""
        if "originalimage" in data:
            url = data["originalimage"].get("source", "")
        elif "thumbnail" in data:
            url = data["thumbnail"].get("source", "")

        if url and url not in used_urls:
            # Skip SVGs and tiny images
            if not url.lower().endswith(".svg"):
                _record_success(source)
                return {"url": url, "source": source, "label": label}
    except Exception:
        _record_failure(source)
    return None


def fetch_dog() -> Optional[dict]:
    """Dog CEO API — extracts breed from URL."""
    source = "dog"
    if not _source_available(source):
        return None
    try:
        r = req.get("https://dog.ceo/api/breeds/image/random", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        url = data.get("message", "")
        if url and url not in used_urls:
            _record_success(source)
            breed = _dog_breed_from_url(url)
            return {"url": url, "source": source, "label": breed}
    except Exception:
        _record_failure(source)
    return None


def fetch_dog_by_breed() -> Optional[dict]:
    """Dog CEO API — fetch a random image from a specific breed."""
    source = "dog_breed"
    if not _source_available(source):
        return None
    try:
        if not hasattr(fetch_dog_by_breed, "_breeds"):
            r = req.get("https://dog.ceo/api/breeds/list/all", timeout=API_TIMEOUT)
            r.raise_for_status()
            breeds_data = r.json().get("message", {})
            fetch_dog_by_breed._breeds = []
            for breed, subs in breeds_data.items():
                if subs:
                    for sub in subs:
                        fetch_dog_by_breed._breeds.append((breed, sub))
                else:
                    fetch_dog_by_breed._breeds.append((breed, None))

        breed_info = random.choice(fetch_dog_by_breed._breeds)
        if breed_info[1]:
            api_path = "{}/{}/images/random".format(breed_info[0], breed_info[1])
            label = _titleize(breed_info[1]) + " " + _titleize(breed_info[0])
        else:
            api_path = "{}/images/random".format(breed_info[0])
            label = _titleize(breed_info[0])

        r = req.get("https://dog.ceo/api/breed/{0}".format(api_path), timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        url = data.get("message", "")
        if url and url not in used_urls:
            _record_success(source)
            return {"url": url, "source": "dog", "label": label}
    except Exception:
        _record_failure(source)
    return None


def fetch_cat() -> Optional[dict]:
    """The Cat API — tries to get breed info."""
    source = "cat"
    if not _source_available(source):
        return None
    try:
        breed_id = random.choice(CAT_BREED_IDS)
        r = req.get(
            "https://api.thecatapi.com/v1/images/search",
            params={"breed_ids": breed_id, "limit": 1},
            timeout=API_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        if data:
            url = data[0].get("url", "")
            breeds = data[0].get("breeds", [])
            label = breeds[0].get("name", "Cat") if breeds else "Cat"
            if url and url not in used_urls:
                _record_success(source)
                return {"url": url, "source": source, "label": label}

        r = req.get("https://api.thecatapi.com/v1/images/search", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        if data:
            url = data[0].get("url", "")
            if url and url not in used_urls:
                _record_success(source)
                return {"url": url, "source": source, "label": "Cat"}
    except Exception:
        _record_failure(source)
    return None


def fetch_fox() -> Optional[dict]:
    source = "fox"
    if not _source_available(source):
        return None
    try:
        r = req.get("https://randomfox.ca/floof/", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        url = data.get("image", "")
        if url and url not in used_urls:
            _record_success(source)
            return {"url": url, "source": source, "label": "Red Fox"}
    except Exception:
        _record_failure(source)
    return None


def fetch_shiba() -> Optional[dict]:
    source = "shiba"
    if not _source_available(source):
        return None
    try:
        r = req.get("https://shibe.online/api/shibes?count=1", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        if data:
            url = data[0]
            if url and url not in used_urls:
                _record_success(source)
                return {"url": url, "source": source, "label": "Shiba Inu"}
    except Exception:
        _record_failure(source)
    return None


def fetch_bird() -> Optional[dict]:
    source = "bird"
    if not _source_available(source):
        return None
    try:
        r = req.get("https://shibe.online/api/birds?count=1", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        if data:
            url = data[0]
            if url and url not in used_urls:
                _record_success(source)
                return {"url": url, "source": source, "label": "Bird"}
    except Exception:
        _record_failure(source)
    return None


def fetch_duck() -> Optional[dict]:
    """Random Duck API."""
    source = "duck"
    if not _source_available(source):
        return None
    try:
        r = req.get("https://random-d.uk/api/v2/random", timeout=API_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        url = data.get("url", "")
        if url and url not in used_urls:
            _record_success(source)
            return {"url": url, "source": source, "label": "Duck"}
    except Exception:
        _record_failure(source)
    return None


def fetch_cat_gif() -> Optional[dict]:
    """CATAAS — Cat as a Service, GIF endpoint."""
    source = "cat_gif"
    if not _source_available(source):
        return None
    try:
        # CATAAS serves a random cat GIF at this URL; add a cache-buster
        url = "https://cataas.com/cat/gif?t=" + str(uuid.uuid4())[:8]
        # Use GET with stream=True so we only check status without downloading
        r = req.get(url, timeout=API_TIMEOUT, allow_redirects=True, stream=True)
        r.close()
        if r.status_code == 200 and url not in used_urls:
            _record_success(source)
            return {"url": url, "source": source, "label": "Cat"}
    except Exception:
        _record_failure(source)
    return None


def fetch_cat_api_gif() -> Optional[dict]:
    """The Cat API — specifically fetch GIFs."""
    source = "cat_api_gif"
    if not _source_available(source):
        return None
    try:
        r = req.get(
            "https://api.thecatapi.com/v1/images/search",
            params={"mime_types": "gif", "limit": 1},
            timeout=API_TIMEOUT,
        )
        r.raise_for_status()
        data = r.json()
        if data:
            url = data[0].get("url", "")
            breeds = data[0].get("breeds", [])
            label = breeds[0].get("name", "Cat") if breeds else "Cat"
            if url and url not in used_urls:
                _record_success(source)
                return {"url": url, "source": source, "label": label}
    except Exception:
        _record_failure(source)
    return None


# Weighted list — Wikipedia is the dominant source for variety. Dog/cat APIs
# are kept at minimal weight to avoid skewing toward domestics.
FETCHERS = [
    (fetch_wikipedia_animal, 14),  # Main variety source — heavily favored
    (fetch_dog, 1),
    (fetch_dog_by_breed, 0),       # disabled — Wikipedia covers dogs
    (fetch_cat, 1),
    (fetch_fox, 1),
    (fetch_shiba, 0),              # disabled — Wikipedia covers shiba
    (fetch_bird, 1),
    (fetch_duck, 1),
    (fetch_cat_gif, 1),
    (fetch_cat_api_gif, 1),
]


def _weighted_fetchers() -> list:
    """Return a shuffled list of fetcher functions weighted by reliability."""
    pool = []
    for fn, weight in FETCHERS:
        pool.extend([fn] * weight)
    random.shuffle(pool)
    return pool


def fetch_one_image() -> Optional[dict]:
    """Try fetchers in weighted random order until one succeeds."""
    for fn in _weighted_fetchers():
        result = fn()
        if result:
            return result
    return None


def fetch_one_image_excluding(source: str) -> Optional[dict]:
    """Fetch an image preferring a different source type."""
    fetchers = _weighted_fetchers()
    for fn in fetchers:
        result = fn()
        if result and result["source"] != source:
            return result
    for fn in fetchers:
        result = fn()
        if result:
            return result
    return None


# ---------------------------------------------------------------------------
# Background cache filling
# ---------------------------------------------------------------------------

def fill_cache(target: int = CACHE_TARGET):
    """Fill image_cache up to target size."""
    attempts = 0
    max_attempts = target * 4
    while len(image_cache) < target and attempts < max_attempts:
        attempts += 1
        img = fetch_one_image()
        if img:
            with cache_lock:
                if img["url"] not in used_urls:
                    image_cache.append(img)


def start_background_fill():
    t = threading.Thread(target=fill_cache, daemon=True)
    t.start()


# ---------------------------------------------------------------------------
# Routes — Pages
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/results")
def results():
    return render_template("results.html")


# ---------------------------------------------------------------------------
# Routes — API
# ---------------------------------------------------------------------------

@app.route("/api/pair")
def api_pair():
    """Return two animal objects with different source types when possible."""
    animals = []

    with cache_lock:
        if image_cache:
            animals.append(image_cache.pop(0))

    if animals:
        first_source = animals[0]["source"]
        with cache_lock:
            for i, img in enumerate(image_cache):
                if img["source"] != first_source:
                    animals.append(image_cache.pop(i))
                    break
            if len(animals) < 2 and image_cache:
                animals.append(image_cache.pop(0))

    while len(animals) < 2:
        if animals:
            img = fetch_one_image_excluding(animals[0]["source"])
        else:
            img = fetch_one_image()
        if img:
            animals.append(img)
        else:
            break

    if len(animals) < 2:
        return jsonify({"error": "Could not fetch enough animal images. Please try again."}), 503

    pair = []
    for a in animals:
        aid = str(uuid.uuid4())[:8]
        used_urls.add(a["url"])
        entry = {"id": aid, "url": a["url"], "source": a["source"], "label": a["label"], "votes": 0}
        animals_seen[aid] = entry
        pair.append({"id": aid, "url": a["url"], "label": a["label"]})

    with cache_lock:
        if len(image_cache) < CACHE_LOW:
            start_background_fill()

    return jsonify({"pair": pair})


@app.route("/api/challenger")
def api_challenger():
    """Return a single new challenger animal."""
    img = None

    with cache_lock:
        if image_cache:
            img = image_cache.pop(0)

    if not img:
        img = fetch_one_image()

    if not img:
        return jsonify({"error": "Could not fetch a challenger. Please try again."}), 503

    aid = str(uuid.uuid4())[:8]
    used_urls.add(img["url"])
    entry = {"id": aid, "url": img["url"], "source": img["source"], "label": img["label"], "votes": 0}
    animals_seen[aid] = entry

    with cache_lock:
        if len(image_cache) < CACHE_LOW:
            start_background_fill()

    return jsonify({"animal": {"id": aid, "url": img["url"], "label": img["label"]}})


@app.route("/api/vote", methods=["POST"])
def api_vote():
    data = request.get_json(force=True)
    winner_id = data.get("winner_id")
    loser_id = data.get("loser_id")

    if not winner_id or not loser_id:
        return jsonify({"error": "winner_id and loser_id required"}), 400

    if winner_id in animals_seen:
        animals_seen[winner_id]["votes"] += 1

    vote_history.append({"winner_id": winner_id, "loser_id": loser_id})

    winner_votes = animals_seen.get(winner_id, {}).get("votes", 0)
    return jsonify({"winner_id": winner_id, "votes": winner_votes})


@app.route("/api/leaderboard")
def api_leaderboard():
    ranked = sorted(animals_seen.values(), key=lambda x: x["votes"], reverse=True)
    board = []
    for aid, a in animals_seen.items():
        board.append({"id": aid, "label": a["label"], "url": a["url"], "votes": a["votes"]})
    board.sort(key=lambda x: x["votes"], reverse=True)
    return jsonify({"leaderboard": board})


@app.route("/api/results")
def api_results():
    if not animals_seen:
        return jsonify({"winner": None, "losers": []})

    ranked = sorted(animals_seen.values(), key=lambda x: (-x["votes"], random.random()))

    winner = ranked[0]
    losers = ranked[1:] if len(ranked) > 1 else []

    def to_obj(a):
        return {"label": a["label"], "url": a["url"], "votes": a["votes"]}

    return jsonify({
        "winner": to_obj(winner),
        "losers": [to_obj(l) for l in losers],
    })


@app.route("/api/reset", methods=["POST"])
def api_reset():
    global animals_seen, used_urls, image_cache, vote_history, used_species
    animals_seen = {}
    used_urls = set()
    image_cache = []
    vote_history = []
    used_species = set()
    start_background_fill()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    start_background_fill()
    port = int(os.environ.get("PORT", 5051))
    app.run(host="0.0.0.0", port=port, debug=False)
else:
    # When run via gunicorn, also start the background cache fill
    start_background_fill()
