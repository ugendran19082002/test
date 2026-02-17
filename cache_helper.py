import time


class DataCache:
    """
    Time-based cache for API data to reduce redundant calls.
    Prevents fetching unchanged candle data repeatedly.
    """
    
    def __init__(self):
        self.cache = {}
        self.timestamps = {}
    
    def get(self, key, max_age_seconds):
        """
        Retrieves cached data if it exists and is not expired.
        
        Args:
            key: Cache key (e.g., "5m_data", "1h_data")
            max_age_seconds: Maximum age in seconds before cache expires
        
        Returns:
            Cached data if valid, None otherwise
        """
        if key in self.cache:
            age = time.time() - self.timestamps[key]
            if age < max_age_seconds:
                return self.cache[key]
        return None
    
    def set(self, key, value):
        """
        Stores data in cache with current timestamp.
        
        Args:
            key: Cache key
            value: Data to cache
        """
        self.cache[key] = value
        self.timestamps[key] = time.time()
    
    def clear(self, key=None):
        """
        Clears cache entry or entire cache.
        
        Args:
            key: Specific key to clear, or None to clear all
        """
        if key:
            self.cache.pop(key, None)
            self.timestamps.pop(key, None)
        else:
            self.cache.clear()
            self.timestamps.clear()
    
    def get_age(self, key):
        """
        Returns age of cached data in seconds.
        
        Args:
            key: Cache key
        
        Returns:
            Age in seconds, or None if key doesn't exist
        """
        if key in self.timestamps:
            return time.time() - self.timestamps[key]
        return None
