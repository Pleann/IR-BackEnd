import pytest

class TestFolders:
    def test_create_folder(self, client, auth_headers):
        res = client.post("/folders",
            json={"folder_name": "My Folder"},
            headers=auth_headers
        )
        assert res.status_code == 200
        assert res.json()["folder_name"] == "My Folder"

    def test_create_duplicate_folder(self, client, auth_headers):
        client.post("/folders",
            json={"folder_name": "Duplicate"},
            headers=auth_headers
        )
        res = client.post("/folders",
            json={"folder_name": "Duplicate"},
            headers=auth_headers
        )
        assert res.status_code == 400

    def test_get_folders(self, client, auth_headers):
        client.post("/folders",
            json={"folder_name": "Get Test"},
            headers=auth_headers
        )
        res = client.get("/folders", headers=auth_headers)
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_rename_folder(self, client, auth_headers):
        create = client.post("/folders",
            json={"folder_name": "Old Name"},
            headers=auth_headers
        )
        folder_id = create.json()["folder_id"]
        res = client.put(f"/folders/{folder_id}",
            json={"folder_name": "New Name"},
            headers=auth_headers
        )
        assert res.status_code == 200
        assert res.json()["folder_name"] == "New Name"

    def test_delete_folder(self, client, auth_headers):
        create = client.post("/folders",
            json={"folder_name": "To Delete"},
            headers=auth_headers
        )
        folder_id = create.json()["folder_id"]
        res = client.delete(f"/folders/{folder_id}", headers=auth_headers)
        assert res.status_code == 200

    def test_unauthorized_access(self, client):
        res = client.get("/folders")
        assert res.status_code == 422  # missing auth header