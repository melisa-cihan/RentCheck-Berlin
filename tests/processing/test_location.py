from mietcheck.processing.location import extract_location


def test_immoscout_detail_fields_are_unescaped_and_merged() -> None:
    summary = {"address": "Dudenstraße 80, 10965 Berlin, Kreuzberg", "lat": 52.48, "lon": 13.38}
    detail = {
        "attributes": {
            "obj_street": "Dudenstra&szlig;e",
            "obj_zipCode": "10965",
            "obj_regio4": "Kreuzberg",
        }
    }
    location = extract_location("immoscout", summary, detail)
    assert location.address.street == "Dudenstraße"
    assert location.address.number == "80"  # kept from the search line
    assert location.address.plz == "10965"


def test_immoscout_hidden_number() -> None:
    detail = {
        "attributes": {
            "obj_street": "Holzmannstr.",
            "obj_houseNumber": "xx",
            "obj_zipCode": "12099",
        }
    }
    location = extract_location("immoscout", {"address": "12099 Berlin, Tempelhof"}, detail)
    assert location.address.street == "Holzmannstr."
    assert location.address.number is None


def test_kleinanzeigen_and_inberlinwohnen() -> None:
    ka = extract_location(
        "kleinanzeigen",
        {"plz": "10557"},
        {"street": "Am Hamburger Bahnhof 1A", "locality": "10557 Berlin - Mitte"},
    )
    assert (ka.address.street, ka.address.number, ka.address.plz) == (
        "Am Hamburger Bahnhof",
        "1A",
        "10557",
    )
    ibw = extract_location(
        "inberlinwohnen",
        {
            "street": "Steegerstraße",
            "house_number": "16A",
            "plz": "13359",
            "lat": 52.56,
            "lon": 13.39,
        },
        None,
    )
    assert (ibw.address.number, ibw.lat) == ("16A", 52.56)
