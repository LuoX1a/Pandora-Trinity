"""Extract the newest complete JPEG, keeping the next partial image for the reader."""
def newest_jpeg(buffer, max_partial=4_000_000):
    start = 0
    newest = None
    count = 0
    while True:
        left = buffer.find(b"\xff\xd8", start)
        if left < 0:
            # SOI may be split across network chunks.
            keep = len(buffer)-1 if buffer.endswith(b"\xff") else len(buffer)
            break
        right = buffer.find(b"\xff\xd9", left+2)
        if right < 0:
            keep = left if len(buffer)-left <= max_partial else len(buffer)-int(buffer.endswith(b"\xff"))
            break
        start = right+2
        newest = left,start
        count += 1
    data = bytes(buffer[newest[0]:newest[1]]) if newest else None
    del buffer[:keep]
    return data,count

