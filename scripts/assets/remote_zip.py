"""Read single members of a zip on a web server without downloading the whole archive."""
import io
import zipfile

from web_files import REQUEST_HEADERS, open_url

READ_AHEAD_BYTES = 1 << 20


class RemoteFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests."""

    def __init__(self, url):
        self.url, self.position = url, 0
        content_range, _ = self._read_range(0, 0)
        self.size = int(content_range.split("/")[1])

    def _read_range(self, first, last):
        """The Content-Range header and the bytes first..last; refuses a server that ignores ranges."""
        with open_url(self.url, headers={**REQUEST_HEADERS, "Range": f"bytes={first}-{last}"}) as response:
            if response.status != 206:
                raise OSError(f"{self.url}: the server does not serve parts of a file")
            return response.headers["Content-Range"], response.read()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        self.position = offset + {io.SEEK_SET: 0, io.SEEK_CUR: self.position, io.SEEK_END: self.size}[whence]
        return self.position

    def readinto(self, buffer):
        if self.position >= self.size:
            return 0
        _, data = self._read_range(self.position, min(self.size, self.position + len(buffer)) - 1)
        buffer[:len(data)] = data
        self.position += len(data)
        return len(data)


def open_remote_zip(url):
    """The zip at url as a zipfile.ZipFile; only the parts read are downloaded."""
    return zipfile.ZipFile(io.BufferedReader(RemoteFile(url), READ_AHEAD_BYTES))
