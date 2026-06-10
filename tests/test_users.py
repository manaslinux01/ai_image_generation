import pytest
from fastapi.testclient import TestClient
from src.main import app
from unittest.mock import patch, Mock
from src.routers.users.users import datetime, parse_date
from sqlalchemy.orm import Session

create_access_token = "src.functions.create_access_token"
decode_access_token = "src.functions.decode_jwt"

@pytest.fixture
def client():
    return TestClient(app)



def test_parse_date():
    # Test case 1: Valid date in the first format
    date_str_1 = '2022-01-15'
    result_1 = parse_date(date_str_1)
    assert result_1 == datetime(2022, 1, 15)

    # Test case 2: Valid date in the second format
    date_str_2 = '15-01-2022'
    result_2 = parse_date(date_str_2)
    assert result_2 == datetime(2022, 1, 15)

    # Test case 3: Invalid date format
    invalid_date_str = '2022/01/15'
    with pytest.raises(ValueError, match="Invalid date format"):
        parse_date(invalid_date_str)


@pytest.mark.asyncio
async def test_count_of_user(client, mocker):
    with patch('src.routers.users.users.SessionLocal') as mock_session_local:
        mock_query = mock_session_local.return_value.query
        mock_count = mock_query.return_value.count
        mock_count.return_value = 5
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": "Bearer fake_access_token"}
        response = client.get(
            "/user_count", 
            headers=headers)
    assert response.status_code == 200
    assert response.json() == {
                "total_sign_up_users": 5,
            }


def test_time_range_user_count(client, mocker):
    with patch("src.routers.users.users.SessionLocal") as mock_session_local:
        # Mock the SessionLocal
        mock_db = Mock(spec=Session)
        mock_session_local.return_value = mock_db
        
        # Mock the behavior of the SessionLocal
        mock_db.query.return_value.filter.return_value.count.return_value = 10
        mock_db.query.return_value.filter.return_value.group_by.return_value.all.return_value = [
            (parse_date("2022-01-01"), 5),
            (parse_date("2022-01-02"), 3),
            (parse_date("2022-01-03"), 2),
        ]
        
        # Define test data
        start_date = "2022-01-01"
        end_date = "2022-01-03"
        mocker.patch(create_access_token, return_value="fake_access_token")
        mocker.patch(decode_access_token, return_value={"sub": "user_id"})
        headers = {"Authorization": "Bearer fake_access_token"}
        
        # Make a request to the endpoint
        response = client.post(
            "/user_count_on_time_range",
            data={"start_date": start_date, "end_date": end_date},
            headers = headers
        )
        
        # Check if the response status code is 200 OK
        assert response.status_code == 200



