import argparse
import re
import sys
import time
from datetime import datetime

import requests


class HTTPBenchmark:
    """Класс для тестирования HTTP серверов"""

    def __init__(self, hosts, count=1, output_file=None):
        """
        Инициализация тестировщика

        Args:
            hosts: список хостов для тестирования
            count: количество запросов к каждому хосту
            output_file: файл для вывода результатов
        """
        self.hosts = hosts
        self.count = count
        self.output_file = output_file
        self.results = {}

    def validate_url(self, url):
        """
        Проверка корректности URL

        Args:
            url: проверяемый URL

        Returns:
            bool: True если URL корректный
        """
        # Простая проверка с помощью регулярного выражения
        pattern = re.compile(
            r"^https?://"  # http:// или https://
            r"(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|"  # домен
            r"localhost|"  # localhost
            r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})"  # или IP
            r"(?::\d+)?"  # опциональный порт
            r"(?:/?|[/?]\S+)$",
            re.IGNORECASE,
        )

        return pattern.match(url) is not None

    def make_request(self, url):
        """
        Выполнение HTTP запроса и замер времени

        Args:
            url: URL для запроса

        Returns:
            dict: результат запроса с временем и статусом
        """
        result = {
            "success": False,
            "error_type": None,
            "time": None,
            "status_code": None,
        }

        try:
            start_time = time.time()
            response = requests.get(url, timeout=5, allow_redirects=True)
            end_time = time.time()

            result["time"] = round((end_time - start_time) * 1000, 2)  # в миллисекундах
            result["status_code"] = response.status_code

            # Проверяем успешность запроса
            if 200 <= response.status_code < 400:
                result["success"] = True
            else:
                result["error_type"] = "http_error"

        except requests.exceptions.ConnectionError:
            result["error_type"] = "connection_error"
        except requests.exceptions.Timeout:
            result["error_type"] = "timeout_error"
        except requests.exceptions.RequestException as e:
            result["error_type"] = "other_error"
        except Exception as e:
            result["error_type"] = "unexpected_error"

        return result

    def run_benchmark(self):
        """Запуск тестирования для всех хостов"""

        print(f"Начинаем тестирование {len(self.hosts)} хостов...")
        print(f"Количество запросов к каждому хосту: {self.count}")
        print("-" * 60)

        for host in self.hosts:
            print(f"\nТестируем: {host}")
            self.results[host] = {
                "times": [],
                "success_count": 0,
                "failed_count": 0,
                "errors_count": 0,
            }

            for i in range(self.count):
                print(f"  Запрос {i + 1}/{self.count}...", end=" ")
                sys.stdout.flush()

                result = self.make_request(host)

                if result["success"]:
                    self.results[host]["success_count"] += 1
                    self.results[host]["times"].append(result["time"])
                    print(f"✓ {result['time']}ms")
                else:
                    if result["error_type"] == "http_error":
                        self.results[host]["failed_count"] += 1
                        print(f"✗ HTTP ошибка (статус: {result['status_code']})")
                    else:
                        self.results[host]["errors_count"] += 1
                        error_messages = {
                            "connection_error": "Ошибка соединения",
                            "timeout_error": "Таймаут",
                            "other_error": "Другая ошибка",
                            "unexpected_error": "Неожиданная ошибка",
                        }
                        print(f"✗ {error_messages.get(result['error_type'], 'Ошибка')}")

    def calculate_statistics(self, times):
        """
        Вычисление статистики по времени

        Args:
            times: список времен ответа

        Returns:
            dict: статистика (min, max, avg)
        """
        if not times:
            return {"min": "-", "max": "-", "avg": "-"}

        return {
            "min": f"{min(times)}ms",
            "max": f"{max(times)}ms",
            "avg": f"{round(sum(times) / len(times), 2)}ms",
        }

    def print_results(self):
        """Вывод результатов тестирования"""

        output_lines = []
        output_lines.append("\n" + "=" * 80)
        output_lines.append("РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ")
        output_lines.append("=" * 80)

        for host, data in self.results.items():
            output_lines.append(f"\nХост: {host}")
            output_lines.append("-" * 40)
            output_lines.append(f"Успешных запросов: {data['success_count']}")
            output_lines.append(f"Запросов с ошибкой (4xx/5xx): {data['failed_count']}")
            output_lines.append(f"Ошибок соединения: {data['errors_count']}")

            stats = self.calculate_statistics(data["times"])
            output_lines.append(f"Минимальное время: {stats['min']}")
            output_lines.append(f"Максимальное время: {stats['max']}")
            output_lines.append(f"Среднее время: {stats['avg']}")

        output_lines.append("\n" + "=" * 80)
        output_lines.append(
            f"Тестирование завершено: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        # Выводим в консоль или файл
        output_text = "\n".join(output_lines)

        if self.output_file:
            try:
                with open(self.output_file, "w", encoding="utf-8") as f:
                    f.write(output_text)
                print(f"\nРезультаты сохранены в файл: {self.output_file}")
            except Exception as e:
                print(f"\nОшибка при сохранении в файл: {e}")
                print("Вывожу результаты в консоль:")
                print(output_text)
        else:
            print(output_text)


def read_hosts_from_file(file_path):
    """
    Чтение списка хостов из файла

    Args:
        file_path: путь к файлу

    Returns:
        list: список хостов
    """
    hosts = []
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                host = line.strip()
                if host and not host.startswith(
                    "#"
                ):  # Пропускаем комментарии и пустые строки
                    hosts.append(host)
    except Exception as e:
        print(f"Ошибка при чтении файла {file_path}: {e}")
        sys.exit(1)

    return hosts


def parse_arguments():
    """Парсинг аргументов командной строки"""

    parser = argparse.ArgumentParser(
        description="Тестирование доступности серверов по HTTP",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Примеры использования:\n"
        "  python bench.py -H https://ya.ru,https://google.com -C 5\n"
        "  python bench.py -F hosts.txt -O results.txt",
    )

    # Создаем взаимоисключающую группу для hosts и file
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-H", "--hosts", help="Список хостов через запятую (без пробелов)"
    )
    group.add_argument(
        "-F", "--file", help="Файл со списком хостов (по одному на строке)"
    )

    parser.add_argument(
        "-C",
        "--count",
        type=int,
        default=1,
        help="Количество запросов к каждому хосту (по умолчанию: 1)",
    )

    parser.add_argument("-O", "--output", help="Файл для сохранения результатов")

    args = parser.parse_args()

    # Проверяем count
    if args.count <= 0:
        print("Ошибка: количество запросов должно быть положительным числом")
        sys.exit(1)

    return args


def main():
    """Основная функция программы"""

    try:
        # Парсим аргументы
        args = parse_arguments()

        # Получаем список хостов
        hosts = []
        if args.hosts:
            # Разбиваем строку с хостами по запятой
            hosts = [host.strip() for host in args.hosts.split(",")]
        elif args.file:
            # Читаем хосты из файла
            hosts = read_hosts_from_file(args.file)

        # Создаем валидатор URL
        benchmark = HTTPBenchmark([], args.count, args.output)

        # Проверяем каждый хост
        valid_hosts = []
        for host in hosts:
            if benchmark.validate_url(host):
                valid_hosts.append(host)
            else:
                print(f"Предупреждение: пропущен некорректный URL - {host}")

        if not valid_hosts:
            print("Ошибка: нет корректных хостов для тестирования")
            sys.exit(1)

        # Запускаем тестирование
        benchmark.hosts = valid_hosts
        benchmark.run_benchmark()
        benchmark.print_results()

    except KeyboardInterrupt:
        print("\n\nТестирование прервано пользователем")
        sys.exit(0)
    except Exception as e:
        print(f"\nПроизошла непредвиденная ошибка: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
