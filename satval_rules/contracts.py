"""Shared static input contracts used by the CLI and project validation."""
from __future__ import annotations

def rf_direction_errors(statements):
    errors=[]
    for statement in statements:
        fact=statement.fact
        # Quoted and unquoted atoms have the same Prolog value. Double-quoted
        # strings, variables and arbitrary terms are not direction atoms.
        if fact and fact.signature=='rfEndpoint/2' and fact.arguments[1] not in {
            'uplink', 'downlink', "'uplink'", "'downlink'",
        }:
            errors.append((statement.id,'rf_direction',
                'rfEndpoint direction must be uplink or downlink; use islEndpoint for an ISL terminal.'))
    return errors

def validate_rf_directions(text: str) -> None:
    from satval_project.prolog import parse_document
    errors=rf_direction_errors(parse_document(text))
    if errors:raise ValueError(errors[0][2])

def operating_mode_errors(statements):
    modes = {}
    errors = []
    for statement in statements:
        fact = statement.fact
        if not fact or fact.signature != 'operatingMode/2':
            continue
        # Static Prolog may quote the same entity or mode atom.
        entity, mode = (arg[1:-1] if arg.startswith("'") and arg.endswith("'") else arg
                        for arg in fact.arguments)
        previous = modes.setdefault(entity, mode)
        if previous != mode:
            errors.append((statement.id, 'conflicting_operating_modes',
                           f'{entity} has conflicting current operating modes ({previous}, {mode}).'))
    return errors

def validate_operating_modes(text: str) -> None:
    from satval_project.prolog import parse_document
    errors = operating_mode_errors(parse_document(text))
    if errors:
        raise ValueError(errors[0][2])


def onboard_scope_errors(statements):
    """An explicit provider must agree with any known spacecraft/ground containment."""
    from satval_project.inventory import atom
    parents = {}
    hosts = {}
    functions = []
    for statement in statements:
        fact = statement.fact
        if not fact:
            continue
        if fact.signature == 'componentOf/2':
            child, parent = map(atom, fact.arguments)
            parents[child] = parent
        elif fact.signature in {'satellite/1', 'groundStation/1', 'attacker/1'}:
            hosts[atom(fact.arguments[0])] = fact.predicate
        elif fact.signature == 'onboardFunction/3':
            functions.append((statement.id, *map(atom, fact.arguments[:2])))
    errors = []
    for identifier, sat, comp in functions:
        host = comp
        seen = set()
        while host in parents and host not in seen and host not in hosts:
            seen.add(host)
            host = parents[host]
        if (comp == sat or comp in hosts or hosts.get(sat, 'satellite') != 'satellite'
                or (host in hosts and host != sat)):
            errors.append((identifier, 'onboard_function_owner',
                           f'onboardFunction: {comp} must be a component of spacecraft {sat}.'))
    return errors
