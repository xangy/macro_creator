import io
import subprocess
from unittest.mock import Mock, patch
import cv2
import numpy as np
from PIL import Image
import pytest

from bluestacks_macro.adb.connector import ADBConnector
from bluestacks_macro.detection.image_detector import ImageDetector
from bluestacks_macro.detection.text_reader import TextReader


@pytest.mark.parametrize('message,expected', [('connected to device', True), ('already connected', True), ('failed', False)])
def test_connect(message, expected):
    with patch('subprocess.run', return_value=Mock(stdout=message)) as run:
        adb = ADBConnector()
        assert adb.connect() is expected
        assert adb.connected is expected
        assert [call.args[0] for call in run.call_args_list] == [
            ["adb", "start-server"], ["adb", "connect", adb.device_id]
        ]


def test_adb_failures_and_commands():
    adb = ADBConnector('device')
    with pytest.raises(ConnectionError):
        adb.execute_command(['shell', 'wm', 'size'])
    with patch('subprocess.run', side_effect=OSError('missing adb')):
        assert not adb.connect()
        assert ADBConnector.list_devices() == []
        adb.disconnect()
        adb.connected = True
        assert adb.execute_command(['shell']) == ''
        assert adb.capture_screenshot() is None
    with patch('subprocess.run', return_value=Mock(stdout='Physical size: 100x200')) as run:
        assert adb.get_screen_size() == (100, 200)
        run.assert_called_with(['adb', '-s', 'device', 'shell', 'wm', 'size'], capture_output=True, text=True, timeout=30)
        adb.disconnect()
        assert not adb.connected
    adb.execute_command = Mock(return_value='bad output')
    assert adb.get_screen_size() == (1920, 1080)
    with patch('time.sleep'):
        adb.tap(1, 2)
        adb.swipe(1, 2, 3, 4)
        adb.type_text('a b')
    calls = [call.args[0] for call in adb.execute_command.call_args_list]
    assert ['shell', 'input', 'tap', '1', '2'] in calls
    assert ['shell', 'input', 'swipe', '1', '2', '3', '4', '300'] in calls
    assert [c[-1] for c in calls if c[:3] == ['shell', 'input', 'text']] == list('a%sb')


def test_discovery_only_connects_open_ports_and_filters_failed_connections():
    sock = Mock()
    sock.__enter__ = Mock(return_value=sock)
    sock.__exit__ = Mock(return_value=False)
    sock.connect_ex.side_effect = [0, 1, 0]
    def run(cmd, **kwargs):
        if cmd == ['adb', 'connect', '127.0.0.1:5557']:
            raise subprocess.CalledProcessError(1, cmd, stderr='failed')
        return Mock(stdout='List of devices attached\n127.0.0.1:5555\tdevice\nother\tdevice\n')
    with patch('socket.socket', return_value=sock), patch('subprocess.run', side_effect=run):
        assert ADBConnector.list_devices(end_port=5557) == ['127.0.0.1:5555']
    with patch('subprocess.run', return_value=Mock(stdout='List of devices attached\nother\tdevice\n')):
        assert ADBConnector.list_devices(scan_ports=False) == ['other']


def test_screenshot_decodes_png():
    adb = ADBConnector()
    adb.connected = True
    buffer = io.BytesIO()
    Image.new('RGB', (5, 4), (255, 0, 0)).save(buffer, format='PNG')
    with patch('subprocess.run', return_value=Mock(returncode=0, stdout=buffer.getvalue())):
        image = adb.capture_screenshot()
        assert image.shape == (4, 5, 3)
        assert image[0, 0].tolist() == [0, 0, 255]
    with patch('subprocess.run', return_value=Mock(returncode=1)):
        assert adb.capture_screenshot() is None


def test_template_matching_uses_real_pixels_and_region_offsets(tmp_path):
    rng = np.random.default_rng(42)
    template = rng.integers(0, 256, (12, 14, 3), dtype=np.uint8)
    screen = np.zeros((80, 100, 3), np.uint8)
    screen[30:42, 40:54] = template
    path = tmp_path / 'template.png'
    cv2.imwrite(str(path), template)
    detector = ImageDetector(threshold=.99)
    result = detector.find_image(screen, str(path), (20, 20, 60, 40))
    assert result[:2] == (47, 36)
    assert result[2] > .99
    assert any((x, y) == (47, 36) for x, y, _ in detector.find_all_images(screen, str(path)))
    assert detector.find_image(np.zeros_like(screen), str(path)) is None
    assert detector.find_image(screen, 'missing.png') is None
    assert detector.find_all_images(screen, 'missing.png') == []
    assert detector.find_image(None, str(path)) is None
    assert detector.find_all_images(None, str(path)) == []


@pytest.mark.parametrize('matrix,valid', [
    (np.eye(3), True), (np.diag([2, 1, 1]), False),
    (np.diag([1, 2, 1]), False), (np.array([[1, .25, 0], [0, 1, 0], [0, 0, 1]]), False),
    (None, False),
])
def test_homography_validation(matrix, valid):
    assert ImageDetector()._validate_homography(matrix) is valid


def test_ocr_cropping_search_errors_and_unavailable():
    reader = TextReader()
    reader.pytesseract = Mock()
    reader.available = True
    reader.pytesseract.image_to_string.return_value = '  Victory!  '
    image = np.zeros((20, 30, 3), np.uint8)
    assert reader.read_text(image, (2, 3, 4, 5)) == 'Victory!'
    assert reader.pytesseract.image_to_string.call_args.args[0].size == (4, 5)
    assert reader.find_text(image, 'VICTORY')
    assert not reader.find_text(image, 'defeat')
    reader.pytesseract.image_to_string.side_effect = RuntimeError('engine missing')
    assert reader.read_text(image) == ''
    reader.available = False
    assert reader.read_text(image) == ''
    with patch.dict('sys.modules', {'pytesseract': None}):
        assert not TextReader().available


@pytest.mark.parametrize('homography', ['valid', 'missing', 'rejected'])
def test_orb_matching_and_fallback_paths(tmp_path, homography):
    from types import SimpleNamespace
    image = np.zeros((30, 40, 3), np.uint8)
    path = tmp_path / 'target.png'
    cv2.imwrite(str(path), image[:10, :12])
    keypoints = [SimpleNamespace(pt=(float(i), float(i))) for i in range(6)]
    descriptors = np.zeros((6, 32), np.uint8)
    orb = Mock()
    orb.detectAndCompute.return_value = (keypoints, descriptors)
    matcher = Mock()
    matcher.knnMatch.return_value = [
        (SimpleNamespace(distance=1, queryIdx=i, trainIdx=i), SimpleNamespace(distance=10))
        for i in range(6)
    ]
    matrix = None if homography == 'missing' else np.eye(3)
    if homography == 'rejected':
        matrix[0, 0] = 3
    with patch('cv2.ORB_create', return_value=orb), patch('cv2.BFMatcher', return_value=matcher), patch('cv2.findHomography', return_value=(matrix, None)), patch('cv2.matchTemplate', return_value=np.array([[0.1]], np.float32)) as fallback:
        result = ImageDetector().find_image(image, str(path))
    if homography == 'valid':
        assert result == (6, 5, 1.0)
        fallback.assert_not_called()
    else:
        assert result is None
        fallback.assert_called_once()


def test_fallback_opencv_error_returns_no_match(tmp_path):
    path = tmp_path / 'target.png'
    image = np.zeros((10, 10, 3), np.uint8)
    cv2.imwrite(str(path), image)
    with patch('cv2.matchTemplate', side_effect=cv2.error('bad input')):
        assert ImageDetector().find_image(image, str(path)) is None



def test_connect_and_refresh_do_not_restart_shared_adb_server():
    with patch('subprocess.run', return_value=Mock(stdout='connected')) as run:
        ADBConnector('device-one').connect()
        ADBConnector.list_devices(scan_ports=False)
    assert not any(call.args[0] == ['adb', 'kill-server'] for call in run.call_args_list)
