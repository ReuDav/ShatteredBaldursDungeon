# Linux build of the game. Debian 11 (glibc 2.31) keeps the binary usable on
# Linux Mint 20+, Ubuntu 20.04+, Debian 11+ and anything newer.
FROM python:3.13-slim-bullseye
# libglib: the mixer of pygame needs it and it must travel with the game.
RUN apt-get update && apt-get install -y --no-install-recommends binutils libglib2.0-0/bullseye && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pygame==2.6.1 numpy==2.5.5 pyinstaller==6.22.3
WORKDIR /src
COPY . /src
RUN python -m PyInstaller --noconfirm --clean --distpath . --workpath /tmp/build helper/linux/game_linux.spec 2>&1 | tail -3 \
 && test -x ShatteredBaldursDungeon \
 && mkdir -p /out/ShatteredBaldursDungeon \
 && cp ShatteredBaldursDungeon helper/linux/OLVASS-EL.txt /out/ShatteredBaldursDungeon/ \
 && chmod 755 /out/ShatteredBaldursDungeon/ShatteredBaldursDungeon \
 && tar -C /out --owner=0 --group=0 -czf /out/ShatteredBaldursDungeon-linux.tar.gz ShatteredBaldursDungeon
CMD ["cat", "/out/ShatteredBaldursDungeon-linux.tar.gz"]
