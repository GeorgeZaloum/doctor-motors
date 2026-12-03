"""Bulk import of makes & models and of cars, from Excel, CSV or XML."""
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.support import data

pytestmark = pytest.mark.django_db

MODELS_CSV = (
    "Make name (EN),Make name (AR),Make country,Model name (EN),Model name (AR),Body type\n"
    "Toyota,تويوتا,Japan,Corolla,كورولا,sedan\n"          # both already in the catalog
    "Toyota,تويوتا,Japan,Crown,كراون,sedan\n"             # new model of a known make
    "Haval,هافال,China,H6,إتش 6,SUV\n"                   # new make and model; body type by its English label
    "Haval,هافال,China,Jolion,جوليون,spaceship\n"         # unknown body type
)


def upload(name: str, text: str | bytes) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, text.encode("utf-8") if isinstance(text, str) else text)


def send(client, kind: str, file: SimpleUploadedFile, commit: bool):
    return client.post("/api/v1/catalog/manage/import/", {"kind": kind, "file": file, "commit": commit},
                       format="multipart")


def test_models_preview_saves_nothing_then_import_and_reimport(make_staff, corolla_ids):
    manager = make_staff("sales_manager")
    preview = data(send(manager.client, "models", upload("range.csv", MODELS_CSV), commit=False))
    assert (preview["created_count"], preview["existing_count"], preview["error_count"]) == (3, 1, 1)
    assert [line["label"] for line in preview["created"]] == ["Toyota Crown", "Haval", "Haval H6"]
    assert preview["committed"] is False
    makes = data(manager.client.get("/api/v1/catalog/makes/"))
    assert not any(m["name_en"] == "Haval" for m in makes)  # the preview was rolled back

    done = data(send(manager.client, "models", upload("range.csv", MODELS_CSV), commit=True))
    assert done["committed"] is True and done["created_count"] == 3
    haval = next(m for m in data(manager.client.get("/api/v1/catalog/makes/")) if m["name_en"] == "Haval")
    assert haval["slug"] == "haval" and haval["country"] == "China"
    h6 = data(manager.client.get(f"/api/v1/catalog/makes/{haval['id']}/models/"))
    assert [(m["name_en"], m["body_type"]) for m in h6] == [("H6", "suv")]

    again = data(send(manager.client, "models", upload("range.csv", MODELS_CSV), commit=True))
    assert (again["created_count"], again["existing_count"], again["error_count"]) == (0, 3, 1)  # nothing changes


def test_nested_xml_and_the_excel_template(make_staff, corolla_ids):
    manager = make_staff("rental_manager")
    xml = ('<?xml version="1.0" encoding="UTF-8"?><catalog><make name_en="Jetour" name_ar="جيتور" country="China">'
           '<model name_en="X70" name_ar="إكس 70" body_type="suv"/><model name_en="Dashing" name_ar="داشينغ"/>'
           "</make></catalog>")
    report = data(send(manager.client, "models", upload("jetour.xml", xml), commit=True))
    assert [line["label"] for line in report["created"]] == ["Jetour", "Jetour X70", "Jetour Dashing"]
    template = manager.client.get("/api/v1/catalog/manage/import/template/", {"kind": "models", "file_type": "xlsx"})
    assert template.status_code == 200 and template["Content-Disposition"].endswith('.xlsx"')
    round_trip = data(send(manager.client, "models", upload("template.xlsx", template.content), commit=False))
    assert round_trip["error_count"] == 0 and round_trip["existing_count"] == 2  # Corolla and RAV4 are already there


def test_cars_are_added_as_drafts_and_known_vins_are_skipped(make_staff, make_listed_car, branch):
    make_listed_car(vin="JTDBR32E720999001", usage="rental")
    manager = make_staff("rental_manager", branch, email="import-boss@dm.test")
    csv = (
        "vin,make,model,year,usage,branch,body_type,fuel_type,transmission,drivetrain,exterior_color,mileage_km,engine_capacity_cc\n"
        "JTDBR32E720999001,Toyota,Corolla,2022,rental,damascus-mezzeh,sedan,petrol,automatic,fwd,White,20000,1598\n"
        "JTDBR32E720999002,تويوتا,كورولا,2023,rental,damascus-mezzeh,sedan,Petrol,CVT,FWD,Grey,12000,1598\n"
        "JTDBR32E720999003,Toyota,Supra,2021,rental,damascus-mezzeh,coupe,petrol,automatic,rwd,Red,5000,2998\n"
        ",Toyota,Corolla,2021,rental,damascus-mezzeh,sedan,petrol,automatic,fwd,Blue,1000,1598\n"
    )
    report = data(send(manager.client, "vehicles", upload("stock.csv", csv), commit=True))
    assert (report["created_count"], report["existing_count"], report["error_count"]) == (1, 1, 2)
    assert "Supra" in report["errors"][0]["message"] or "model" in report["errors"][0]["message"]
    cars = data(manager.client.get("/api/v1/catalog/vehicles/", {"search": "JTDBR32E720999002"}))
    assert len(cars) == 1 and cars[0]["status"] == "draft"


def test_who_may_import_and_unsafe_files(make_staff, corolla_ids, branch):
    agent = make_staff("sales_agent", branch)
    assert send(agent.client, "models", upload("range.csv", MODELS_CSV), commit=False).status_code == 403
    manager = make_staff("sales_manager")
    bomb = ('<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
            '<catalog><make name_en="&b;"/></catalog>')
    refused = send(manager.client, "models", upload("bomb.xml", bomb), commit=False)
    assert refused.status_code == 422
    assert send(manager.client, "models", upload("range.pdf", "%PDF"), commit=False).status_code == 422
    sales_cars = send(manager.client, "vehicles", upload("stock.csv", "vin,make\nX,Toyota\n"), commit=False)
    assert data(sales_cars)["error_count"] == 1
