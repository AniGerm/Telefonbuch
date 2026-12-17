"""Unit tests for contact mapping, fax fallback, and vCard export."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

from contacts import contact_from_row, facsimile_number
from ldap_directory import contact_attributes, surname_from_name
from vcard import contact_to_vcard, contacts_to_vcf


class FaxFallbackTests(unittest.TestCase):
    def test_prefers_fax(self) -> None:
        self.assertEqual(facsimile_number({"fax": "030-9", "telefon": "030-1"}), "030-9")

    def test_falls_back_to_telefon(self) -> None:
        self.assertEqual(facsimile_number({"fax": "", "telefon": "030-1"}), "030-1")


class LdapMappingTests(unittest.TestCase):
    def test_surname_and_fax_attribute(self) -> None:
        contact = {
            "id": 7,
            "name": "IT Service Müller",
            "fachrichtung": "IT-Support",
            "bsnr": "24h",
            "betriebsstaette": "Zentrale",
            "adresse": "Technikweg 5",
            "telefon": "030-111111",
            "fax": "",
            "email": "it@example.test",
        }
        attrs = contact_attributes(contact)
        self.assertEqual(attrs["cn"], [b"IT Service M\xc3\xbcller"])
        self.assertEqual(attrs["sn"], [b"M\xc3\xbcller"])
        self.assertEqual(attrs["facsimileTelephoneNumber"], [b"030-111111"])
        self.assertEqual(attrs["telephoneNumber"], [b"030-111111"])
        self.assertEqual(attrs["mail"], [b"it@example.test"])
        self.assertEqual(attrs["ou"], [b"IT-Support"])
        self.assertEqual(surname_from_name("IT Service Müller"), "Müller")


class VcardTests(unittest.TestCase):
    def test_exports_voice_and_fax(self) -> None:
        card = contact_to_vcard(
            {
                "id": 1,
                "name": "Praxis Test",
                "fachrichtung": "Fax",
                "bsnr": "Hinweis",
                "betriebsstaette": "",
                "adresse": "Hauptstr. 1",
                "telefon": "030111",
                "fax": "030222",
                "email": "a@b.c",
            }
        )
        self.assertIn("BEGIN:VCARD", card)
        self.assertIn("FN:Praxis Test", card)
        self.assertIn("TEL;TYPE=VOICE,WORK:030111", card)
        self.assertIn("TEL;TYPE=FAX,WORK:030222", card)
        self.assertIn("EMAIL;TYPE=INTERNET:a@b.c", card)
        self.assertTrue(card.endswith("END:VCARD\r\n") or "END:VCARD" in card)

    def test_fax_fallback_in_vcard(self) -> None:
        card = contact_to_vcard(
            {
                "id": 2,
                "name": "Nur Telefon",
                "fachrichtung": "",
                "bsnr": "",
                "betriebsstaette": "",
                "adresse": "",
                "telefon": "0171",
                "fax": "",
                "email": "",
            }
        )
        self.assertIn("TEL;TYPE=FAX,WORK:0171", card)

    def test_row_mapping_includes_new_fields(self) -> None:
        row = (3, "Max", "IT", "HINW-AUTO-1", "", "Adr", "111", "222", "m@x")
        data = contact_from_row(row)
        self.assertEqual(data["bsnr"], "")
        self.assertEqual(data["fax"], "222")
        self.assertEqual(data["email"], "m@x")
        self.assertIn("BEGIN:VCARD", contacts_to_vcf([data]))


class ArztAndCategoryTests(unittest.TestCase):
    def test_copy_target_uses_bsnr_for_doctors(self) -> None:
        from contacts import copy_target, is_arzt

        doctor = {
            "typ": "arzt",
            "bsnr": "123456789",
            "telefon": "030-111",
        }
        self.assertTrue(is_arzt(doctor))
        self.assertEqual(copy_target(doctor), ("123456789", "BSNR"))

    def test_copy_target_uses_phone_for_others(self) -> None:
        from contacts import copy_target, is_arzt

        other = {
            "typ": "sonstiges",
            "bsnr": "HINW-1",
            "telefon": "030-222",
        }
        self.assertFalse(is_arzt(other))
        self.assertEqual(copy_target(other), ("030-222", "Telefonnummer"))

    def test_nine_digit_hint_marks_arzt(self) -> None:
        from contacts import contact_from_row

        row = (1, "Dr. Test", "Urologie", "123 456 789", "", "", "030-1", "", "", "sonstiges")
        data = contact_from_row(row)
        self.assertTrue(data["is_arzt"])
        self.assertEqual(data["copy_label"], "BSNR")
        self.assertEqual(data["copy_value"], "123 456 789")

    def test_resolve_category_is_case_insensitive(self) -> None:
        import tempfile

        import config
        from categories import ensure_category_schema, resolve_category, seed_categories
        from contacts import connect_db, create_doctors_table

        handle = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        handle.close()
        previous = config.DATABASE_NAME
        config.DATABASE_NAME = handle.name
        try:
            conn = connect_db()
            cursor = conn.cursor()
            create_doctors_table(cursor)
            ensure_category_schema(cursor)
            seed_categories(cursor)
            conn.commit()
            conn.close()
            self.assertEqual(resolve_category("urologie", kind="arzt"), "Urologie")
            self.assertEqual(resolve_category("  TAXI  ", kind="sonstiges"), "Taxi")
            self.assertEqual(resolve_category("urologie", kind="sonstiges"), "Urologie")
        finally:
            config.DATABASE_NAME = previous
            os.unlink(handle.name)


if __name__ == "__main__":
    unittest.main()
