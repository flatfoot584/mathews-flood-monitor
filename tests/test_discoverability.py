import json
import re
import unittest
from pathlib import Path

import feedback
import publish_site
import resident_ui
import seo
import site_config
from pages import pilot as pilot_page

ROOT = Path(__file__).resolve().parent.parent
PAGE = '<!DOCTYPE html><html><head><title>A &amp; B</title><meta name="description" content="Desc here"></head><body></body></html>'


class SeoTests(unittest.TestCase):
    def test_canonical_open_graph_and_json_ld_are_added(self):
        out = seo.inject(PAGE, 'about.html')
        self.assertIn('<link rel="canonical" href="%sabout.html">' % site_config.SITE_URL, out)
        self.assertIn('property="og:title" content="A &amp; B"', out)
        self.assertIn('property="og:description" content="Desc here"', out)
        ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', out).group(1)
        self.assertEqual(json.loads(ld)['url'], site_config.SITE_URL + 'about.html')

    def test_home_page_canonical_is_the_site_root(self):
        self.assertIn('rel="canonical" href="%s"' % site_config.SITE_URL, seo.inject(PAGE, 'index.html'))

    def test_existing_description_is_kept_and_missing_one_is_supplied(self):
        self.assertEqual(seo.inject(PAGE, 'about.html').count('name="description"'), 1)
        bare = seo.inject('<html><head><title>x</title></head></html>', 'alerts.html')
        self.assertIn('name="description"', bare)

    def test_duplicate_and_redirect_pages_are_not_indexed(self):
        for name in ('subscribe.html', 'flood_dashboard.html'):
            self.assertIn('noindex', seo.inject(PAGE, name))

    def test_crawler_files_are_published_and_list_every_indexable_page(self):
        self.assertIn('robots.txt', publish_site.PUBLIC_FILES)
        self.assertIn('sitemap.xml', publish_site.PUBLIC_FILES)
        sitemap = (ROOT / 'sitemap.xml').read_text()
        for name in ('', 'about.html', 'alerts.html', 'guide.html', 'data.html', 'science.html', 'gwynns_island.html'):
            self.assertIn('<loc>%s%s</loc>' % (site_config.SITE_URL, name), sitemap)
        self.assertNotIn('subscribe.html', sitemap)
        robots = (ROOT / 'robots.txt').read_text()
        self.assertIn('Sitemap: %ssitemap.xml' % site_config.SITE_URL, robots)
        self.assertNotIn('Disallow: /', robots)


class NavAndFeedbackTests(unittest.TestCase):
    def test_every_page_navbar_links_to_the_exploratory_page(self):
        import generate_dashboard as dashboard  # noqa: F401
        status = {'current_conditions': {}, 'data_quality': {'state': 'healthy', 'reasons': []}}
        nav = resident_ui.navbar('live', status)
        self.assertIn('href="gwynns_island.html"', nav)
        self.assertIn('experimental', nav)

    def test_feedback_prefers_the_form_and_falls_back_to_github(self):
        self.assertEqual(feedback.feedback_url(), site_config.FEEDBACK_FORM_URL or site_config.GITHUB_ISSUES_URL)
        block = feedback.feedback_html()
        self.assertIn('id="feedback"', block)
        self.assertIn('911', block)
        self.assertIn('Never go into floodwater', block)

    def test_pilot_page_is_indexable_has_input_section_and_interactive_chart(self):
        page = pilot_page.build_pilot_html(None, json.loads((ROOT / 'zones' / 'gwynns-island.geometry.json').read_text()))
        self.assertNotIn('noindex', page)
        self.assertIn('id="feedback"', page)
        self.assertIn('<script src="assets/chart.umd.min.js"></script>', page)
        self.assertIn('<canvas id="pilot-chart"', page)
        self.assertIn('Exploring: Gwynn', page)


if __name__ == '__main__':
    unittest.main()
