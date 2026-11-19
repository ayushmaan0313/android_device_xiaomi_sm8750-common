#!/vendor/bin/sh
# The Dolby service builds dax_sqlite3.db from /vendor/etc/dolby/dax-default.xml
# only when the database does not exist, then reads the database. When the
# shipped XML changes, drop the database once so the new defaults take effect.
# Bump REV together with configs/dolby/dax-default.xml.
REV=1
D=/data/vendor/dolby
M=$D/.dax_config_rev
[ -d "$D" ] || exit 0
[ "$(cat "$M" 2>/dev/null)" = "$REV" ] && exit 0
rm -f "$D/dax_sqlite3.db" "$D/dax_sqlite3.db-journal" "$D/dax_sqlite3.db-wal" "$D/dax_sqlite3.db-shm"
echo "$REV" > "$M"
