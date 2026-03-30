import pytest

class TestBookmarks:
    def test_create_bookmark(self, client, auth_headers):
        res = client.post("/bookmarks",
            json={"recipe_id": 100, "rating": 4},
            headers=auth_headers
        )
        assert res.status_code == 200
        assert res.json()["recipe_id"] == 100

    def test_create_duplicate_bookmark(self, client, auth_headers):
        client.post("/bookmarks",
            json={"recipe_id": 200, "rating": 3},
            headers=auth_headers
        )
        res = client.post("/bookmarks",
            json={"recipe_id": 200, "rating": 5},
            headers=auth_headers
        )
        assert res.status_code == 400
        assert "Already bookmarked" in res.json()["detail"]

    def test_get_bookmarks(self, client, auth_headers):
        client.post("/bookmarks",
            json={"recipe_id": 300, "rating": 5},
            headers=auth_headers
        )
        res = client.get("/bookmarks", headers=auth_headers)
        assert res.status_code == 200
        assert isinstance(res.json(), list)

    def test_get_bookmarks_sorted_by_rating(self, client, auth_headers):
        res = client.get("/bookmarks?sort=rating", headers=auth_headers)
        assert res.status_code == 200

    def test_get_bookmarks_sorted_by_date(self, client, auth_headers):
        res = client.get("/bookmarks?sort=date", headers=auth_headers)
        assert res.status_code == 200

    def test_update_bookmark_rating(self, client, auth_headers):
        create = client.post("/bookmarks",
            json={"recipe_id": 400, "rating": 3},
            headers=auth_headers
        )
        bookmark_id = create.json()["bookmark_id"]
        res = client.put(f"/bookmarks/{bookmark_id}",
            json={"rating": 5},
            headers=auth_headers
        )
        assert res.status_code == 200

    def test_delete_bookmark(self, client, auth_headers):
        create = client.post("/bookmarks",
            json={"recipe_id": 500, "rating": 2},
            headers=auth_headers
        )
        bookmark_id = create.json()["bookmark_id"]
        res = client.delete(f"/bookmarks/{bookmark_id}", headers=auth_headers)
        assert res.status_code == 200

    def test_bookmark_in_folder(self, client, auth_headers):
        folder = client.post("/folders",
            json={"folder_name": "Bookmark Folder"},
            headers=auth_headers
        )
        folder_id = folder.json()["folder_id"]
        res = client.post("/bookmarks",
            json={"recipe_id": 600, "rating": 4, "folder_id": folder_id},
            headers=auth_headers
        )
        assert res.status_code == 200