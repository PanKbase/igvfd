"""Show anonymous users only a public subset of human donor fields.

Signed-in users (session cookie or access key) see full human donor records.
Anonymous users see only the fields in PUBLIC_DONOR_FIELDS, wherever a donor
appears: donor pages, searches, reports and donors embedded in other records.
It is an allowlist, so fields added to the schema later stay hidden.

Anonymous requests are also refused when they could reveal hidden values
indirectly: filtering on hidden donor fields, free-text search over donors,
and matrix/summary views of donors. Sorting or selecting hidden fields is
ignored.

To publish every donor field later, remove this module from igvfd/__init__.py.
"""
import json
import re

from pyramid.httpexceptions import HTTPBadRequest
from pyramid.tweens import EXCVIEW

from igvfd.searches.defaults import FREE_TEXT_QUERIES


PUBLIC_DONOR_FIELDS = frozenset([
    'accession',
    'center_donor_id',
    'collections',
    # Needed for links, titles and lists; none of them carry donor data.
    '@id',
    '@type',
    'uuid',
    'status',
    'summary',
])

# Search types whose results include human donors.
DONOR_SEARCH_TYPES = frozenset(['HumanDonor', 'Donor', 'Item', '*'])

# Property names that link from another record to human donors.
DONOR_LINK_FIELDS = frozenset(['donors', 'donor', 'related_donors'])

DONOR_PATH_PREFIXES = ('/human-donors', '/donors')

MATRIX_PATH_PREFIXES = ('/matrix', '/summary', '/audit')

# Query parameters that are not filters and never select donor data.
NON_FILTER_PARAMS = frozenset([
    'config',
    'datastore',
    'debug',
    'format',
    'frame',
    'from',
    'limit',
    'mode',
    'type',
])

DONOR_ITEM_ID = re.compile(r'^/human-donors/[^/?]+/$')


def includeme(config):
    config.add_tween('.donor_privacy.donor_privacy_tween_factory', under=EXCVIEW)


def sees_full_donors(request):
    try:
        return request.authenticated_userid is not None
    except Exception:
        # Fail closed: treat a broken login as anonymous.
        return False


def public_item_types(request, item_types):
    """Default search types for this request: no human donors for anonymous users."""
    if sees_full_donors(request):
        return item_types
    return [item_type for item_type in item_types if item_type != 'HumanDonor']


def searches_donors(request):
    if request.path.startswith(DONOR_PATH_PREFIXES):
        return True
    types = request.params.getall('type')
    if not types and request.params.get('mode') == 'picker':
        return True
    return any(item_type in DONOR_SEARCH_TYPES for item_type in types)


def is_hidden_path(path, donor_search):
    """True if the dotted field path reads a hidden donor field."""
    segments = path.split('.')
    if donor_search and segments[0] not in PUBLIC_DONOR_FIELDS:
        return True
    for segment, next_segment in zip(segments, segments[1:]):
        if segment in DONOR_LINK_FIELDS and next_segment not in PUBLIC_DONOR_FIELDS:
            return True
    return False


def check_query_params(request):
    """Refuse filters and text search that read hidden donor fields.

    Hidden `field` and `sort` values are dropped instead of refused, so report
    pages that list every column still load.
    """
    donor_search = searches_donors(request)
    if donor_search and request.path.startswith(MATRIX_PATH_PREFIXES):
        raise HTTPBadRequest(explanation='Sign in to view summaries of human donors.')
    dropped = []
    for key, value in request.GET.items():
        if key in NON_FILTER_PARAMS:
            continue
        if key in FREE_TEXT_QUERIES:
            if donor_search:
                raise HTTPBadRequest(explanation='Sign in to search human donors by text.')
        elif key in ('field', 'sort'):
            if is_hidden_path(value.lstrip('-'), donor_search):
                dropped.append((key, value))
        elif is_hidden_path(key.rstrip('!'), donor_search):
            raise HTTPBadRequest(
                explanation=f'Sign in to filter human donors by {key.rstrip("!")}.'
            )
    if dropped:
        kept = [item for item in request.GET.items() if item not in dropped]
        request.GET.clear()
        request.GET.extend(kept)


def is_donor(node):
    types = node.get('@type')
    if isinstance(types, list) and 'HumanDonor' in types:
        return True
    item_id = node.get('@id')
    return isinstance(item_id, str) and DONOR_ITEM_ID.match(item_id) is not None


def strip_donor(node):
    return {key: value for key, value in node.items() if key in PUBLIC_DONOR_FIELDS}


def strip_donors(node):
    """Return a copy of node with hidden fields removed from every donor in it."""
    if isinstance(node, list):
        return [strip_donors(child) for child in node]
    if isinstance(node, dict):
        if is_donor(node):
            return strip_donor(node)
        return {key: strip_donors(value) for key, value in node.items()}
    return node


def strip_search_fields(result, donor_search):
    """Drop facets, columns and sorts on hidden donor fields from a search result."""
    if isinstance(result.get('facets'), list):
        result['facets'] = [
            facet for facet in result['facets']
            if not is_hidden_path(facet.get('field', ''), donor_search)
        ]
        shown = {facet.get('field') for facet in result['facets']}
        if isinstance(result.get('facet_groups'), list):
            groups = []
            for group in result['facet_groups']:
                fields = [field for field in group.get('facet_fields', []) if field in shown]
                if fields:
                    groups.append({**group, 'facet_fields': fields})
            result['facet_groups'] = groups
    for key in ('columns', 'result_columns', 'sort'):
        if isinstance(result.get(key), dict):
            result[key] = {
                field: value for field, value in result[key].items()
                if not is_hidden_path(field, donor_search)
            }


def is_donor_context(request):
    context = getattr(request, 'context', None)
    return getattr(context, 'item_type', None) == 'human_donor'


def filter_response(request, response):
    if response.content_type != 'application/json':
        return response
    donor_search = searches_donors(request)
    body = response.body
    if not body:
        return response
    if not (donor_search or is_donor_context(request) or b'/human-donors/' in body):
        return response
    data = json.loads(body)
    if isinstance(data, dict) and is_donor_context(request) and '@id' not in data:
        data = strip_donor(data)
    data = strip_donors(data)
    if isinstance(data, dict):
        strip_search_fields(data, donor_search)
    response.body = json.dumps(data).encode('utf-8')
    return response


def donor_privacy_tween_factory(handler, registry):

    def donor_privacy_tween(request):
        if request.method not in ('GET', 'HEAD') or sees_full_donors(request):
            return handler(request)
        check_query_params(request)
        return filter_response(request, handler(request))

    return donor_privacy_tween
