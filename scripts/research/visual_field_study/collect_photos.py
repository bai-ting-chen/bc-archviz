"""Put photographs of one search on the list of a visual field study, for one looker.

    python collect_photos.py <study folder> <looker> <commons|gbif|inaturalist|openverse> "<search>" <how many>
    python collect_photos.py categories "<words>"               names of categories on Commons

What one looker has, the other does not get. Read the titles: a search that missed is taken back with record_looks.py drop."""
from pathlib import Path
import sys

from photo_list import read_list, with_new, write_list
from photo_sources import SOURCES, commons_categories, until_refused


def main():
    """Search and add."""
    sys.stdout.reconfigure(errors="replace")            # a search word may hold letters the console lacks
    if sys.argv[1] == "categories":
        for name, files, inside in commons_categories(sys.argv[2]):
            print(f"{name}: {files} files, {inside} subcategories")
        return
    study, looker, source, search, count = sys.argv[1:]
    if source not in SOURCES:
        raise SystemExit(f"no source {source}; there are {', '.join(SOURCES)}")
    Path(study).mkdir(parents=True, exist_ok=True)
    before = read_list(study, new=True)
    after = with_new(before, until_refused(SOURCES[source](search)), looker, search, int(count))
    write_list(study, after)
    for row in after[len(before):]:
        print(row["number"], row["title"][:90], "|", row["author"][:30])
    print(f"{len(after)-len(before)} of {count} new for {looker} from {source}, \"{search}\"; the list has {len(after)}")


main()
