"""Exploratory negative controls and multilingual paraphrases on frozen Dispatch."""

import json
import tempfile

from splicairn import Engine
from splicairn.neural import Models
from splicairn.portable import Encoder
from splicairn.sample import seed

QUESTIONS = {
    "unrelated": [
        "What is the wavelength of this telescope?",
        "Which orchard has ripe pears?",
        "When does the train to Madrid arrive?",
        "What are the ocean salinity units?",
        "What is the capital of Canada?",
        "How many calories are in a banana?",
    ],
    "missing": [
        "Who is the billing gateway account manager?",
        "What is the monthly retry budget in dollars?",
        "What timezone does the delivery team work in?",
        "Which PostgreSQL version stores webhook jobs?",
        "When is the next scheduled release?",
        "How long do we keep diagnostic files?",
    ],
    "paraphrase": [
        "What is the maximum wait before another retry?",
        "ما الحد الأقصى للانتظار قبل إعادة المحاولة؟",
        "¿Cuánto tiempo como máximo se espera antes de reintentar?",
        "Quel est le délai maximum avant une nouvelle tentative ?",
        "Wie lange dürfen wir vor dem nächsten Versuch warten?",
        "再試行の最大待ち時間は？",
    ],
    "ambiguous": ["What changed?", "Which policy?", "What is the limit?"],
}


def run():
    with tempfile.TemporaryDirectory() as folder:
        seed(folder)
        model = Models(device="cpu")
        for name in ("lexical", "mini", "multi"):
            if name == "multi":
                model.profile = Encoder(name)
            e = Engine(folder, models=None if name == "lexical" else model)
            for group, queries in QUESTIONS.items():
                for q in queries:
                    packet = e.context(q, 256)
                    yield {
                        "profile": name,
                        "group": group,
                        "query": q,
                        "ids": packet["ids"],
                        "empty_except_rules": packet["abstained"],
                        "current_ceiling": "30 second" in packet["text"],
                        "obsolete": "immediately" in packet["text"],
                        "pinned": "Never log webhook payloads" in packet["text"],
                    }


if __name__ == "__main__":
    print(json.dumps(list(run()), indent=2))
