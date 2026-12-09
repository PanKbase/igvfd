import pytest

from igvfd.donor_privacy import PUBLIC_DONOR_FIELDS


pytestmark = [pytest.mark.indexing]


def test_donor_privacy_search_anonymous(workbook, anontestapp):
    res = anontestapp.get('/search/?type=HumanDonor&frame=embedded&limit=all')
    assert res.json['total'] > 0
    for donor in res.json['@graph']:
        assert set(donor) <= PUBLIC_DONOR_FIELDS
    for facet in res.json['facets']:
        assert facet['field'] in PUBLIC_DONOR_FIELDS | {'type'}
    for group in res.json.get('facet_groups', []):
        assert set(group['facet_fields']) <= PUBLIC_DONOR_FIELDS | {'type'}
    assert set(res.json['columns']) <= PUBLIC_DONOR_FIELDS


def test_donor_privacy_search_signed_in(workbook, testapp):
    res = testapp.get('/search/?type=HumanDonor&frame=embedded&limit=all')
    assert all('lab' in donor for donor in res.json['@graph'])
    assert any(facet['field'] == 'gender' for facet in res.json['facets'])


def test_donor_privacy_search_anonymous_refuses_hidden_filters(workbook, anontestapp):
    anontestapp.get('/search/?type=HumanDonor&taxa=Homo%20sapiens', status=400)
    anontestapp.get('/search/?type=HumanDonor&searchTerm=sapiens', status=400)
    anontestapp.get('/human-donors/?taxa=Homo%20sapiens', status=400)
    anontestapp.get('/report.tsv?type=HumanDonor&taxa=Homo%20sapiens', status=400)


def test_donor_privacy_search_anonymous_ignores_hidden_field_and_sort(workbook, anontestapp):
    res = anontestapp.get('/report/?type=HumanDonor&field=accession&field=taxa&sort=-taxa')
    assert 'field=taxa' not in res.json['@id']
    for donor in res.json['@graph']:
        assert 'taxa' not in donor


def test_donor_privacy_search_anonymous_default_types_skip_donors(workbook, anontestapp, testapp):
    res = anontestapp.get('/search/?searchTerm=sapiens&limit=all')
    assert not any('HumanDonor' in item['@type'] for item in res.json['@graph'])
    res = testapp.get('/search/?searchTerm=sapiens&limit=all')
    assert any('HumanDonor' in item['@type'] for item in res.json['@graph'])


def test_donor_privacy_report_tsv_anonymous(workbook, anontestapp, testapp):
    lines = anontestapp.get('/report.tsv?type=HumanDonor&sort=accession').body.splitlines()
    header = lines[1].split(b'\t')
    full_header = testapp.get('/report.tsv?type=HumanDonor&sort=accession').body.splitlines()[1].split(b'\t')
    assert len(header) < len(full_header)
    assert b'Taxa' not in header
    assert len(lines) > 2
