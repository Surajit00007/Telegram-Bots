# ======================
# tmdb_client.py - small TMDb integration module
# ======================
"""
Simple TMDb client wrapper. Uses the TMDb API to search movies, fetch details,
and fetch watch/providers for streaming links.
Requires TMDB_API_KEY in env.
"""
import os
import requests
from typing import List, Dict, Optional

TMDB_API_KEY = os.getenv("TMDB_API_KEY", "YOUR_TMDB_API_KEY")  # set in .env

TMDB_BASE = "https://api.themoviedb.org/3"

def tmdb_get(path: str, params: Dict = None) -> Dict:
    if params is None:
        params = {}
    params["api_key"] = TMDB_API_KEY
    r = requests.get(f"{TMDB_BASE}{path}", params=params, timeout=10)
    r.raise_for_status()
    return r.json()

def search_movies(query: str, page: int = 1) -> List[Dict]:
    data = tmdb_get("/search/movie", {"query": query, "page": page, "include_adult": False})
    return data.get("results", [])

def get_movie_details(movie_id: int) -> Dict:
    return tmdb_get(f"/movie/{movie_id}", {"append_to_response": "credits,release_dates"})

def get_watch_providers(movie_id: int, country: str = "US") -> Dict:
    # returns providers per country
    data = tmdb_get(f"/movie/{movie_id}/watch/providers")
    return data.get("results", {}).get(country, {})

def discover_by_genres(genres: List[int], sort_by:str="popularity.desc", page:int=1) -> List[Dict]:
    params = {"with_genres": ",".join(map(str, genres)), "sort_by": sort_by, "page": page}
    data = tmdb_get("/discover/movie", params)
    return data.get("results", [])

def get_genre_map() -> Dict[int,str]:
    data = tmdb_get("/genre/movie/list")
    return {g["id"]: g["name"] for g in data.get("genres", [])}
