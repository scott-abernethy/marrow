// Finds the markers from mark.c in what a terminal reads. For both probes, which have their own now() and note().
// A marker is ESC ]7777;NAME BEL, which terminals ignore. It may be split between two reads.
static const char MARK[] = "\033]7777;";
static struct { char b[96]; size_t n; } tails[1024];
static void scan(int fd, const char *b, size_t n) {
    if (fd < 0 || fd >= 1024) return;
    double t = now();
    // While text is printing, only the start of the marker is looked for, which costs next to nothing.
    char *joined = NULL;
    const char *s = b;
    size_t len = n;
    if (tails[fd].n) {
        len = tails[fd].n + n;
        joined = malloc(len);
        memcpy(joined, tails[fd].b, tails[fd].n);
        memcpy(joined + tails[fd].n, b, n);
        s = joined;
        tails[fd].n = 0;
    }
    const char *p = s, *end = s + len;
    while ((p = memmem(p, end - p, MARK, 7))) {
        const char *e = memchr(p, 7, end - p);
        if (!e) break;
        note("M %.6f %.*s\n", t, (int)(e - p - 7), p + 7);
        p = e;
    }
    if (!p) for (p = end - (len < 6 ? len : 6); p < end && memcmp(p, MARK, end - p); p++) {}
    if (p < end && end - p < 96) memcpy(tails[fd].b, p, tails[fd].n = end - p);
    free(joined);
}
