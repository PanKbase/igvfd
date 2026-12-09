import pytest

from pyramid.httpexceptions import HTTPBadRequest
from pyramid.testing import DummyRequest

from igvfd.donor_privacy import PUBLIC_DONOR_FIELDS
from igvfd.donor_privacy import check_query_params
from igvfd.donor_privacy import is_hidden_path
from igvfd.donor_privacy import strip_donors


@pytest.fixture
def released_human_donor(testapp, lab, award):
    item = {
        'award': award['@id'],
        'lab': lab['@id'],
        'taxa': 'Homo sapiens',
        'center_donor_id': 'SAMN00000001',
        'collections': ['IIDP'],
        'age': 22,
        'bmi': 34.8,
        'gender': 'Male',
        'living_donor': False,
        'cause_of_death': 'Anoxia',
        'status': 'released',
    }
    return testapp.post_json('/human_donor', item, status=201).json['@graph'][0]


@pytest.fixture
def released_primary_cell(testapp, other_lab, award, released_human_donor, sample_term_pluripotent_stem_cell):
    item = {
        'award': award['@id'],
        'lab': other_lab['@id'],
        'sources': [other_lab['@id']],
        'donors': [released_human_donor['@id']],
        'sample_terms': [sample_term_pluripotent_stem_cell['@id']],
        'status': 'released',
    }
    return testapp.post_json('/primary_cell', item, status=201).json['@graph'][0]


def _request(path, query=None):
    from webob.multidict import MultiDict
    request = DummyRequest(path=path)
    request.GET = request.params = MultiDict(query or {})
    return request


@pytest.mark.parametrize('path,donor_search,hidden', [
    ('accession', True, False),
    ('center_donor_id', True, False),
    ('collections', True, False),
    ('status', True, False),
    ('age', True, True),
    ('audit.WARNING.category', True, True),
    ('age', False, False),
    ('lab.title', False, False),
    ('donors.accession', False, False),
    ('donors', False, False),
    ('donors.gender', False, True),
    ('samples.donors.hba1c', False, True),
    ('related_donors.donor.age', False, True),
])
def test_donor_privacy_is_hidden_path(path, donor_search, hidden):
    assert is_hidden_path(path, donor_search) is hidden


def test_donor_privacy_strip_donors_keeps_only_public_fields():
    donor = {
        '@id': '/human-donors/PKBDO0000AAA/',
        '@type': ['HumanDonor', 'Donor', 'Item'],
        'accession': 'PKBDO0000AAA',
        'center_donor_id': 'SAMN00000001',
        'collections': ['IIDP'],
        'age': 22,
        'hla_typing': ['A,2-3,OPO'],
        'new_schema_field': 'hidden by default',
    }
    data = {
        '@id': '/primary-cells/PKBSM0000AAA/',
        'description': 'kept',
        'donors': [donor, '/human-donors/PKBDO0000BBB/'],
    }
    stripped = strip_donors(data)
    assert stripped['description'] == 'kept'
    assert stripped['donors'][1] == '/human-donors/PKBDO0000BBB/'
    assert set(stripped['donors'][0]) == {
        '@id', '@type', 'accession', 'center_donor_id', 'collections'
    }
    # The original is not changed (it may be a cached embed).
    assert donor['age'] == 22


def test_donor_privacy_strip_donors_keeps_collection_listing():
    listing = {'@id': '/human-donors/', '@type': ['HumanDonorCollection', 'Collection'], 'total': 1}
    assert strip_donors(listing) == listing


@pytest.mark.parametrize('path,query', [
    ('/search/', {'type': 'HumanDonor', 'age': '22'}),
    ('/search/', {'type': 'HumanDonor', 'age!': '22'}),
    ('/search/', {'type': 'Donor', 'gender': 'Male'}),
    ('/search/', {'type': 'HumanDonor', 'searchTerm': 'Anoxia'}),
    ('/search/', {'type': 'Item', 'query': 'Anoxia'}),
    ('/search/', {'mode': 'picker', 'searchTerm': 'Anoxia'}),
    ('/human-donors/', {'bmi': '34.8'}),
    ('/search/', {'type': 'AnalysisSet', 'donors.gender': 'Male'}),
    ('/report.tsv', {'type': 'PrimaryCell', 'donors.age': '22'}),
    ('/matrix/', {'type': 'HumanDonor'}),
    ('/summary/', {'type': 'HumanDonor'}),
])
def test_donor_privacy_check_query_params_refuses(path, query):
    with pytest.raises(HTTPBadRequest):
        check_query_params(_request(path, query))


@pytest.mark.parametrize('path,query', [
    ('/search/', {'type': 'HumanDonor', 'center_donor_id': 'SAMN00000001'}),
    ('/search/', {'type': 'HumanDonor', 'collections': 'IIDP', 'status': 'released'}),
    ('/search/', {'type': 'AnalysisSet', 'searchTerm': 'islet', 'lab.title': 'x'}),
    ('/search/', {'searchTerm': 'islet'}),
    ('/search/', {'type': 'AnalysisSet', 'donors.accession': 'PKBDO0000AAA'}),
    ('/human-donors/PKBDO0000AAA/', {'frame': 'object'}),
])
def test_donor_privacy_check_query_params_allows(path, query):
    check_query_params(_request(path, query))


def test_donor_privacy_check_query_params_drops_hidden_field_and_sort():
    from webob.multidict import MultiDict
    request = _request('/report/')
    request.GET = request.params = MultiDict([
        ('type', 'HumanDonor'),
        ('field', 'accession'),
        ('field', 'age'),
        ('sort', '-bmi'),
        ('sort', 'center_donor_id'),
    ])
    check_query_params(request)
    assert list(request.GET.items()) == [
        ('type', 'HumanDonor'),
        ('field', 'accession'),
        ('sort', 'center_donor_id'),
    ]


@pytest.mark.parametrize('frame', ['', '?frame=object', '?frame=embedded', '?frame=page', '@@object'])
def test_donor_privacy_anonymous_sees_public_fields(released_human_donor, anontestapp, frame):
    res = anontestapp.get(released_human_donor['@id'] + frame)
    assert set(res.json) <= PUBLIC_DONOR_FIELDS
    assert res.json['accession'] == released_human_donor['accession']
    assert res.json['center_donor_id'] == 'SAMN00000001'
    assert res.json['collections'] == ['IIDP']
    assert 'age' not in res.json


def test_donor_privacy_anonymous_head(released_human_donor, anontestapp):
    anontestapp.head(released_human_donor['@id'], status=200)


def test_donor_privacy_anonymous_by_uuid(released_human_donor, anontestapp):
    res = anontestapp.get('/' + released_human_donor['uuid'] + '/', status=301).follow()
    assert 'age' not in res.json


def test_donor_privacy_signed_in_sees_everything(released_human_donor, testapp, authenticated_testapp):
    for app in (testapp, authenticated_testapp):
        res = app.get(released_human_donor['@id'])
        assert res.json['age'] == 22
        assert res.json['cause_of_death'] == 'Anoxia'


def test_donor_privacy_embedded_donor_stripped(released_primary_cell, anontestapp, testapp):
    res = anontestapp.get(released_primary_cell['@id'])
    donor = res.json['donors'][0]
    assert donor['accession']
    assert 'age' not in donor
    assert 'gender' not in donor
    res = testapp.get(released_primary_cell['@id'])
    assert res.json['donors'][0]['age'] == 22


def test_donor_privacy_anonymous_cannot_sign_up(anontestapp):
    csrf_token = str(anontestapp.get('/session').json['_csrft_'])
    anontestapp.post_json(
        '/users/@@sign-up',
        {'accessToken': 'anything'},
        headers={'X-CSRF-Token': csrf_token},
        status=403,
    )
