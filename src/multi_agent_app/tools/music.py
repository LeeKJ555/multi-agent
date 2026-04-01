import ast

from langchain_core.tools import tool


def get_music_tools(db):
    @tool
    def get_albums_by_artist(artist: str):
        """Get albums by an artist."""
        return db.run(
            f"""
            SELECT Album.Title, Artist.Name
            FROM Album
            JOIN Artist ON Album.ArtistId = Artist.ArtistId
            WHERE Artist.Name LIKE '%{artist}%';
            """,
            include_columns=True,
        )

    @tool
    def get_tracks_by_artist(artist: str):
        """Get songs by an artist (or similar artists)."""
        return db.run(
            f"""
            SELECT Track.Name as SongName, Artist.Name as ArtistName
            FROM Album
            LEFT JOIN Artist ON Album.ArtistId = Artist.ArtistId
            LEFT JOIN Track ON Track.AlbumId = Album.AlbumId
            WHERE Artist.Name LIKE '%{artist}%';
            """,
            include_columns=True,
        )

    @tool
    def get_songs_by_genre(genre: str):
        """Fetch songs by genre."""
        genre_ids = db.run(f"SELECT GenreId FROM Genre WHERE Name LIKE '%{genre}%'")
        if not genre_ids:
            return f"No songs found for the genre: {genre}"

        genre_ids = ast.literal_eval(genre_ids)
        genre_id_list = ", ".join(str(gid[0]) for gid in genre_ids)

        songs = db.run(
            f"""
            SELECT Track.Name as SongName, Artist.Name as ArtistName
            FROM Track
            LEFT JOIN Album ON Track.AlbumId = Album.AlbumId
            LEFT JOIN Artist ON Album.ArtistId = Artist.ArtistId
            WHERE Track.GenreId IN ({genre_id_list})
            GROUP BY Artist.Name
            LIMIT 8;
            """,
            include_columns=True,
        )
        if not songs:
            return f"No songs found for the genre: {genre}"

        formatted_songs = ast.literal_eval(songs)
        return [
            {"Song": song["SongName"], "Artist": song["ArtistName"]}
            for song in formatted_songs
        ]

    @tool
    def check_for_songs(song_title: str):
        """Check if a song exists by name."""
        return db.run(
            f"""
            SELECT * FROM Track WHERE Name LIKE '%{song_title}%';
            """,
            include_columns=True,
        )

    return [get_albums_by_artist, get_tracks_by_artist, get_songs_by_genre, check_for_songs]
