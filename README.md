# show-cards

New and upcoming episodes of the shows in `shows.json`, as cards for couch-tv (`home.custom_cards`).
A GitHub Action runs `make_cards.py` every 4 hours and commits `cards.json`. Data: [TVmaze](https://www.tvmaze.com/api).

Edit `shows.json` (one show name per line in the list) to change what is tracked.
