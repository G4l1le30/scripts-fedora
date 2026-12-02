import requests

download = "https://annas-archive-api.p.rapidapi.com/download"

querystring = {"md5": "50fe760b0364fb9b3e0957e2f7b34c6c"}

headers = {
    "x-rapidapi-key": "9f28e6542fmshbdaca2453a80f4cp171b58jsn2f33b9d40b4b",
    "x-rapidapi-host": "annas-archive-api.p.rapidapi.com",
    "Content-Type": "application/json",
}

response = requests.get(download, headers=headers, params=querystring)

print(response.json())

# import requests
#
# url = "https://annas-archive-api.p.rapidapi.com/search"
#
# querystring = {
#     "q": "ghidra",
#     "cat": "fiction, nonfiction, comic, magazine, musicalscore, other, unknown",
#     "page": "1",
#     "ext": "pdf, epub, mobi, azw3",
#     "sort": "mostRelevant",
#     "source": "libgenLi, libgenRs",
# }
#
# headers = {
#     "x-rapidapi-key": "9f28e6542fmshbdaca2453a80f4cp171b58jsn2f33b9d40b4b",
#     "x-rapidapi-host": "annas-archive-api.p.rapidapi.com",
#     "Content-Type": "application/json",
# }
#
# response = requests.get(url, headers=headers, params=querystring)
#
# print(response.json())
