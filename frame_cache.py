from collections import OrderedDict


class FrameCache:

    def __init__(self, max_items=50):
        self.cache = OrderedDict()
        self.max_items = max_items

    def get(self, key):
        if key not in self.cache:
            return None

        self.cache.move_to_end(key)
        return self.cache[key]

    def put(self, key, value):
        self.cache[key] = value
        self.cache.move_to_end(key)

        if len(self.cache) > self.max_items:
            self.cache.popitem(last=False)