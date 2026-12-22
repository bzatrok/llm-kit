# curl before and after the fix, built with AddressSanitizer (ASan), which reports memory errors.
# The checksums are those of the releases on curl.se.
FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev make ca-certificates curl
ADD --checksum=sha256:d3a19aeea301085a56c32bc0f7d924a818a7893af253e41505d1e26d7db8e95a https://curl.se/download/curl-8.3.0.tar.gz /src/
ADD --checksum=sha256:816e41809c043ff285e8c0f06a75a1fa250211bbfb2dc0a037eeef39f1a9e427 https://curl.se/download/curl-8.4.0.tar.gz /src/
RUN set -e; for v in 8.3.0 8.4.0; do \
      cd /src; tar xzf curl-$v.tar.gz; cd curl-$v; \
      CFLAGS="-g -O1 -fsanitize=address -fno-omit-frame-pointer" ./configure --disable-shared --without-ssl --without-libpsl --without-zlib --disable-ldap --disable-manual > /dev/null; \
      make -j4 > /dev/null; cp src/curl /usr/local/bin/curl-$v; \
    done
COPY lab.py /lab.py
RUN useradd lab
USER lab
ENV ASAN_OPTIONS=detect_leaks=0
ENTRYPOINT ["python3", "-I", "/lab.py"]
