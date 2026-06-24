import os
import requests
from collections import defaultdict

REGISTRY_DOCKER_URL = "https://repo.site.com"
NEXUS_CLEANUP_USERNAME = os.environ.get('NEXUS_CLEANUP_USERNAME')
NEXUS_CLEANUP_PASSWORD = os.environ.get('NEXUS_CLEANUP_PASSWORD')
NEXUS_REPOSITORIES = ['docker-private']  # Ваши репозитории

def get_all_components():
    """Получение всех компонентов (тегов) из репозиториев."""
    components = []
    for repo in NEXUS_REPOSITORIES:
        continuation_token = None
        while True:
            params = {'repository': repo}
            if continuation_token:
                params['continuationToken'] = continuation_token
            response = requests.get(
                f"{REGISTRY_DOCKER_URL}/service/rest/v1/components",
                params=params,
                auth=(NEXUS_USERNAME, NEXUS_PASSWORD)
            )
            response.raise_for_status()
            data = response.json()
            for item in data['items']:
                components.append({
                    'name': item['name'],
                    'version': item['version']
                })
            continuation_token = data.get('continuationToken')
            if not continuation_token:
                break
    return components

def count_tags_per_image(components):
    """Группировка тегов по имени образа и подсчет количества."""
    image_tags = defaultdict(list)
    for comp in components:
        image_tags[comp['name']].append(comp['version'])

    # Преобразуем в список словарей для удобной сортировки
    result = []
    for image, tags in image_tags.items():
        result.append({
            'image': image,
            'tag_count': len(tags),
            'tags': tags  # Опционально: список всех тегов
        })
    return result

def main():
    print("Получение списка всех компонентов из Nexus...")
    all_components = get_all_components()
    print(f"Всего компонентов (тегов): {len(all_components)}")

    print("Подсчет количества тегов для каждого образа...")
    images_stats = count_tags_per_image(all_components)

    # Сортировка по убыванию количества тегов
    images_stats.sort(key=lambda x: x['tag_count'], reverse=True)

    print("\nОбразы с наибольшим количеством тегов:")
    print("-" * 50)
    for item in images_stats[:20]:  # Покажем топ-20
        print(f"{item['image']}: {item['tag_count']} тегов")
        # Если нужно увидеть все теги, раскомментируйте следующую строку:
        # print(f"  Теги: {', '.join(item['tags'])}")

if __name__ == "__main__":
    main()
