"""The "we are looking for input" block and the link shared by every page.

The destination is the Google Form in site_config.FEEDBACK_FORM_URL when set, otherwise the GitHub issue form.
"""
import html

from site_config import FEEDBACK_FORM_URL, GITHUB_ISSUES_URL


def feedback_url():
    return FEEDBACK_FORM_URL or GITHUB_ISSUES_URL


def feedback_html(css_class='card'):
    url = html.escape(feedback_url(), quote=True)
    needs_account = '' if FEEDBACK_FORM_URL else ' (needs a free GitHub account)'
    privacy = ('The form is hosted by Google, so Google receives what you type. Leave out anything you do not want shared; contact details are optional.'
               if FEEDBACK_FORM_URL else
               'GitHub issues are public. Do not post anything you want to keep private, and use "report a problem" rather than posting a home address.')
    return f'''<section class="{css_class}" id="feedback" style="margin-top:12px"><h2>We are looking for your input</h2>
<p>This is an independent, open-source community research project, and it is only as good as the local knowledge behind it. If you live, work or drive in Mathews County, we would like to hear from you:</p>
<ul><li><strong>Flooding you have seen:</strong> the date, the road or place, and roughly how deep the water was (a photo helps if you took one safely).</li>
<li><strong>Corrections:</strong> a road or ditch drawn wrongly, a culvert, a low spot, a place that floods that we do not show.</li>
<li><strong>Interest in your area:</strong> which neighborhoods you would like covered next.</li>
<li><strong>Researchers, county staff and engineers:</strong> data, methods, or collaboration.</li></ul>
<p><a href="{url}" target="_blank" rel="noopener"><strong>Send us a report, correction or question</strong></a>{needs_account}. {privacy}</p>
<p class="note">Never go into floodwater to take a measurement. Reports are not reviewed in real time and are not emergency reports: <strong>in an emergency call 911.</strong> Reports are unverified until checked, and we may use them (without your name) to test and improve the estimates.</p></section>'''
