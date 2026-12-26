import json
import sqlite3
import unittest

from services.database import _normalize_subtitle_tracks_migration
from services.subtitles import (
    clean_subtitle_text,
    deduplicate_subtitle_tracks,
    detect_language_from_text,
    normalize_srt,
    normalize_subtitle_label,
    normalize_vtt,
    subtitle_suffix,
)


class SubtitleCleaningAndLabelTests(unittest.TestCase):
    def test_clean_subtitle_text_strips_html_ass_timestamps_and_entities(self):
        raw = r'{\an8}<font color="#ffff00"><i>¡Hola&nbsp;&amp;&nbsp;&quot;adiós&quot;!</i></font><br/><c.yellow>Segunda <00:01:02.500>línea</c>'
        cleaned = clean_subtitle_text(raw)
        self.assertEqual(cleaned, '¡Hola & "adiós"!\nSegunda línea')

    def test_clean_subtitle_text_strips_escaped_html_tags(self):
        self.assertEqual(clean_subtitle_text("&lt;i&gt;Hola&lt;/i&gt;"), "Hola")
        self.assertEqual(clean_subtitle_text('&amp;lt;font color="#fff"&amp;gt;Mundo&amp;lt;/font&amp;gt;'), "Mundo")

    def test_clean_subtitle_text_preserves_plain_text_and_less_than_heart(self):
        self.assertEqual(clean_subtitle_text("Te quiero <3"), "Te quiero <3")
        self.assertEqual(clean_subtitle_text("A < B y C > D"), "A < B y C > D")

    def test_normalize_srt_cleans_tags_and_drops_empty_cues(self):
        srt = (
            "1\n"
            "00:00:01.000 --> 00:00:03.000\n"
            "<font color=\"white\"><b>Hola</b></font><br><i>mundo</i> &amp; más\n\n"
            "2\n"
            "00:00:04,000 --> 00:00:05,000\n"
            "{\\pos(100,200)}   \n\n"
            "3\n"
            "00:00:06,000 --> 00:00:08,000\n"
            "{\\an8}Texto final &quot;ok&quot;\n"
        )
        out = normalize_srt(srt)
        self.assertIn("1\r\n00:00:01,000 --> 00:00:03,000\r\nHola\r\nmundo & más", out)
        self.assertIn("2\r\n00:00:06,000 --> 00:00:08,000\r\nTexto final \"ok\"", out)
        self.assertNotIn("<font", out)
        self.assertNotIn("{\\an8}", out)
        self.assertNotIn("00:00:04,000", out)

    def test_normalize_vtt_cleans_cues_and_preserves_header(self):
        vtt = (
            "WEBVTT\nKind: captions\nLanguage: es\n\n"
            "00:00:01.200 --> 00:00:03.500 align:middle\n"
            "<c.white>Hola&nbsp;<i>mundo</i></c>\n\n"
            "00:00:04.000 --> 00:00:05.000\n"
            "<font color=\"#fff\">   </font>\n\n"
            "00:00:06.000 --> 00:00:08.000\n"
            "<v Protagonista>¡Vamos!</v>\n"
        )
        out = normalize_vtt(vtt)
        self.assertTrue(out.startswith("WEBVTT\nKind: captions\nLanguage: es\n\n"))
        self.assertIn("00:00:01.200 --> 00:00:03.500 align:middle\nHola mundo", out)
        self.assertIn("00:00:06.000 --> 00:00:08.000\n¡Vamos!", out)
        self.assertNotIn("00:00:04.000", out)
        self.assertNotIn("<font", out)
        self.assertNotIn("<c.white>", out)

    def test_normalize_subtitle_label_removes_site_names_and_unifies_variants(self):
        iso, label = normalize_subtitle_label(
            raw_title="[www.descargacine.com] Español Latino (Forzados) PelisPlus.tv",
            lang_code="",
        )
        self.assertEqual(iso, "spa")
        self.assertEqual(label, "Español (Latino · Forzados)")

        iso2, label2 = normalize_subtitle_label(
            raw_title="SubDivX - Castellano España",
            lang_code="spa",
        )
        self.assertEqual(iso2, "spa")
        self.assertEqual(label2, "Español (España)")

        iso3, label3 = normalize_subtitle_label(
            raw_title="OpenSubtitles.org English SDH [www.hackstore.net]",
            lang_code="eng",
        )
        self.assertEqual(iso3, "eng")
        self.assertEqual(label3, "Inglés (SDH)")

        iso4, label4 = normalize_subtitle_label(
            raw_title="www.cuevana.biz rip",
            lang_code="und",
            filename="",
        )
        self.assertEqual(iso4, "und")
        self.assertEqual(label4, "Subtítulo")

    def test_no_false_positives_from_movie_titles_and_suffix_only_detection(self):
        cases = [
            ("It (2017)", "It (2017).srt"),
            ("El Laberinto de Fauno", "El Laberinto de Fauno.srt"),
            ("La La Land", "La La Land.srt"),
            ("Cast Away BRRip", "Cast Away BRRip.srt"),
            ("Blade Runner Director's Cut", "Blade Runner Director's Cut.srt"),
        ]
        for video_base, sub_name in cases:
            suf = subtitle_suffix(video_base, sub_name)
            iso, label = normalize_subtitle_label(lang_code="und", filename=suf)
            self.assertEqual(iso, "und", msg=f"Unexpected lang {iso} for {sub_name}")
            self.assertEqual(label, "Subtítulo", msg=f"Unexpected label {label} for {sub_name}")

        suf_forced = subtitle_suffix("Pelicula (2020)", "Pelicula (2020).es.forced.srt")
        self.assertEqual(suf_forced, "es.forced")
        self.assertEqual(normalize_subtitle_label(lang_code="und", filename=suf_forced), ("spa", "Español (Forzados)"))

    def test_detect_language_from_text(self):
        spa_sample = "¿Cómo estás? No sé por qué me dijiste eso, pero mañana vamos todos para allá con el equipo. ¡Gracias señor!"
        eng_sample = "What are you doing here? I don't think that we should go to the house with them, thank you for your help."
        por_sample = "Você não sabe o que está acontecendo aqui hoje, mas nós vamos para a casa com os amigos. Obrigado!"
        self.assertEqual(detect_language_from_text(spa_sample), "spa")
        self.assertEqual(detect_language_from_text(eng_sample), "eng")
        self.assertEqual(detect_language_from_text(por_sample), "por")
        self.assertEqual(detect_language_from_text("Hola mundo"), "und")

    def test_deduplicate_subtitle_tracks_numbers_only_duplicates(self):
        tracks = [
            {"title": "Español (Latino)"},
            {"title": "Español (Latino)"},
            {"title": "Inglés (SDH)"},
            {"title": "Español (Forzados)"},
        ]
        dedup = deduplicate_subtitle_tracks(tracks)
        self.assertEqual(
            [t["title"] for t in dedup],
            ["Español (Latino) #1", "Español (Latino) #2", "Inglés (SDH)", "Español (Forzados)"],
        )

    def test_db_migration_normalizes_subtitle_tracks_json(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE media (id INTEGER PRIMARY KEY, subtitle_tracks TEXT)")
        dirty = json.dumps([
            {"language": "spa", "title": "[www.descargacine.com] Latino Forzado", "codec": "subrip"},
            {"language": "eng", "title": "OpenSubtitles.org SDH", "codec": "subrip"},
        ])
        conn.execute("INSERT INTO media (id, subtitle_tracks) VALUES (1, ?)", (dirty,))
        conn.commit()

        updated = _normalize_subtitle_tracks_migration(conn)
        self.assertEqual(updated, 1)
        row = conn.execute("SELECT subtitle_tracks FROM media WHERE id = 1").fetchone()
        parsed = json.loads(row[0])
        self.assertEqual([t["title"] for t in parsed], ["Español (Latino · Forzados)", "Inglés (SDH)"])
        # Idempotencia: segunda corrida no vuelve a migrar
        self.assertEqual(_normalize_subtitle_tracks_migration(conn), 0)
        conn.close()

    def test_roku_prefer_srt_and_token_on_combined_subtitles(self):
        import os, tempfile
        from routes.hls import _build_combined_subtitles
        with tempfile.TemporaryDirectory() as tmp:
            vid = os.path.join(tmp, "Movie.mkv")
            open(vid, "wb").close()
            fake_analysis = {
                "embedded_subtitles": [
                    {"sub_index": 0, "stream_index": 2, "language": "spa", "title": "Español (Latino)", "raw_title": "Latino"}
                ]
            }
            subs = _build_combined_subtitles(vid, media_id=99, token="tok123", analysis=fake_analysis, prefer_srt=True)
            self.assertEqual(len(subs), 1)
            self.assertIn("/api/hls/subtitle/0.srt?id=99&token=tok123", subs[0]["url"])
            self.assertEqual(subs[0]["title"], "Español (Latino)")


if __name__ == "__main__":
    unittest.main()
